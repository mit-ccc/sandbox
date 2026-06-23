"""Celery tasks for syncing Cortico data with the CCC database."""

from typing import Any

import requests
from celery import chord, group
from flask import current_app

from app import db
from app.celery import celery_app
from app.dbutils.accounts import get_user_by_id
from app.dbutils.conversations import (
    get_conversations_by_project,
    get_or_create_conversation,
)
from app.dbutils.projects import (
    add_user_to_project,
    get_or_create_organization,
    get_or_create_project,
    get_organization_by_id,
    get_project_by_id,
    get_project_by_resource_type_and_cortico_id,
    get_projects_by_cortico_id,
    update_project,
)
from app.dbutils.roles import (
    add_permission_to_role,
    add_user_to_role,
    get_or_create_permission,
    get_or_create_role,
)
from app.errors import SessionExpiredError
from app.services.cortico_sync import (
    conversation_needs_sync,
    get_cortico_resource_data_from_dict,
)
from app.utils.common import (
    COLLECTION_RESOURCE_TYPE,
    COLLECTION_SYNC_LOCK_TYPE,
    CORPUS_RESOURCE_TYPE,
    ORGANIZATION_SYNC_LOCK_TYPE,
    release_lock,
    set_lock,
)
from app.utils.cortico import (
    get_collection_conversations,
    get_cortico_conversation_by_id,
    get_cortico_role_data,
    get_organization_collections,
)


@celery_app.task(  # type: ignore[untyped-decorator]
    autoretry_for=(requests.ConnectionError, requests.Timeout),
    max_retries=5,
    queue="background",  # Low-priority queue
    retry_backoff=True,
    soft_time_limit=1500,  # 25 minutes soft limit
    time_limit=1800,  # 30 minutes hard limit
)
def get_conversation_data(
    user_id: int, conversation_cortico_id: int, api_key: str | None = None
) -> dict[str, Any]:
    """
    Get the formatted data for a single conversation.

    Args:
        user_id: The ID of the user to fetch the conversation for
        conversation_cortico_id: The Cortico ID of the conversation to fetch
        api_key: Optional API key; when provided, bypasses user token auth

    Returns:
        The formatted conversation data
    """
    try:
        if api_key is not None:
            conversation_data_list = get_cortico_conversation_by_id(
                conversation_cortico_id,
                api_key=api_key,
                rate_limiter=current_app.rate_limiter,
            )
        else:
            user_tokens = current_app.token_storage.get_tokens(user_id)
            conversation_data_list = get_cortico_conversation_by_id(
                conversation_cortico_id,
                access_token=user_tokens.get("accessToken"),
                refresh_token=user_tokens.get("refreshToken"),
                token_storage=current_app.token_storage,
                user_id=user_id,
                rate_limiter=current_app.rate_limiter,
            )
        conversation_data = conversation_data_list[0]
        return {
            "cortico_id": conversation_data["id"],
            "recording_platform": conversation_data["source_type"],
            "start_time": conversation_data["start_time"],
            "title": conversation_data["title"],
        }

    except Exception as e:
        current_app.logger.error(
            f"Failed to get conversation data for {conversation_cortico_id}: {e}",
            exc_info=True,
        )
        return {}


@celery_app.task(  # type: ignore[untyped-decorator]
    autoretry_for=(requests.ConnectionError, requests.Timeout),
    max_retries=5,
    queue="background",  # Low-priority queue
    retry_backoff=True,
    soft_time_limit=1500,  # 25 minutes soft limit
    time_limit=1800,  # 30 minutes hard limit
)
def get_role_data(role_data: dict[str, Any], user_id: int) -> dict[str, Any]:
    """
    Get a single role's formatted data from the Cortico API.

    Args:
        role_data: The role data to sync
        user_id: The ID of the user to sync the role for

    Returns:
        The formatted role data, with formatted permissions
    """
    # Verify and format role data
    role_cortico_id = role_data.get("id")
    role_type = role_data.get("role_type")
    role_resource, role_resource_cortico_id = get_cortico_resource_data_from_dict(
        role_data
    )
    if (
        role_cortico_id is None
        or role_type is None
        or role_resource is None
        or role_resource_cortico_id is None
    ):
        current_app.logger.warning(f"Invalid role data: {role_data}")
        return {}

    formatted_role_data = {
        "cortico_id": role_cortico_id,
        "permissions": [],
        "resource": role_resource,
        "resource_cortico_id": role_resource_cortico_id,
        "role_name": role_type,
    }

    try:
        # Get role data from Cortico
        user_tokens = current_app.token_storage.get_tokens(user_id)
        role_data_list = get_cortico_role_data(
            access_token=user_tokens.get("accessToken"),
            rate_limiter=current_app.rate_limiter,
            refresh_token=user_tokens.get("refreshToken"),
            role_id=role_cortico_id,
            token_storage=current_app.token_storage,
            user_id=user_id,
        )
        role_data = role_data_list[0]
        role_permissions = role_data.get("permissions", [])

        for permission in role_permissions:
            # Verify permission data
            permission_resource, permission_resource_cortico_id = (
                get_cortico_resource_data_from_dict(permission)
            )
            if permission_resource is None or permission_resource_cortico_id is None:
                current_app.logger.warning(
                    "Failed to sync permission "
                    f"{permission.get('operation', 'unknown')} "
                    f"({permission.get('resource', 'unknown')}): "
                    "Invalid resource or resource ID"
                )
                continue

            # Format permission
            formatted_permission = {
                "operation": permission["operation"],
                "resource": permission_resource,
                "resource_cortico_id": permission_resource_cortico_id,
            }
            formatted_role_data["permissions"].append(formatted_permission)

        return formatted_role_data

    except Exception as e:
        current_app.logger.error(
            f"Failed to get data for role {role_cortico_id} for user {user_id}: {e}",
            exc_info=True,
        )
        return {}


@celery_app.task(  # type: ignore[untyped-decorator]
    autoretry_for=(requests.ConnectionError, requests.Timeout),
    max_retries=5,
    queue="background",  # Low-priority queue
    retry_backoff=True,
    soft_time_limit=3000,  # 50 minutes soft limit
    time_limit=3600,  # 60 minutes hard limit
)
def release_organization_lock(organization_cortico_id: int) -> None:
    """
    Release the organization sync lock.

    Args:
        organization_cortico_id: The Cortico ID of the organization
    """
    release_lock(
        lock_type=ORGANIZATION_SYNC_LOCK_TYPE, object_id=organization_cortico_id
    )
    current_app.logger.info(
        f"Released organization {organization_cortico_id} sync lock."
    )


@celery_app.task(  # type: ignore[untyped-decorator]
    autoretry_for=(requests.ConnectionError, requests.Timeout),
    max_retries=5,
    retry_backoff=True,
    queue="background",  # Low-priority queue
    soft_time_limit=3000,  # 50 minutes soft limit
    time_limit=3600,  # 60 minutes hard limit
)
def sync_collection(
    collection_data: dict[str, Any], organization_id: int, user_id: int
) -> None:
    """
    Sync a single collection and its conversations with the Cortico API.

    Args:
        collection_data: The collection data to sync
        organization_id: The CCC ID of the organization the collection belongs to
        user_id: The ID of the user to sync the collection for
    """
    # Verify collection data
    collection_cortico_id = collection_data.get("id")
    title = collection_data.get("title")
    if collection_cortico_id is None or title is None:
        current_app.logger.warning("Invalid collection data")
        return

    current_app.logger.info(f"Syncing collection: {title} ({collection_cortico_id})")

    # Start collection sync lock
    if not set_lock(
        lock_type=COLLECTION_SYNC_LOCK_TYPE,
        object_id=collection_cortico_id,
        timeout=3600,
    ):
        # Sync already in progress, skipping
        return

    # Write collection
    try:
        # Get organization
        organization = get_organization_by_id(organization_id)
        if not organization:
            current_app.logger.error(
                f"Organization with id {organization_id} not found"
            )
            release_lock(
                lock_type=COLLECTION_SYNC_LOCK_TYPE, object_id=collection_cortico_id
            )
            return

        # Get user
        user = get_user_by_id(user_id)
        if not user:
            current_app.logger.error(f"User with id {user_id} not found")
            release_lock(
                lock_type=COLLECTION_SYNC_LOCK_TYPE, object_id=collection_cortico_id
            )
            return

        # Get or create collection project
        description = f"Project for Cortico collection {collection_cortico_id}"
        collection_project = get_or_create_project(
            accounts=[user],
            cortico_resource_id=collection_cortico_id,
            cortico_resource_type=COLLECTION_RESOURCE_TYPE,
            description=description,
            organization=organization,
            project_name=title,
        )

    except Exception as e:
        current_app.logger.error(
            f"Failed to sync collection {title}, error in CCC db: {e}",
            exc_info=True,
        )
        release_lock(
            lock_type=COLLECTION_SYNC_LOCK_TYPE, object_id=collection_cortico_id
        )
        return

    # Read conversations
    if collection_project.cortico_id is None:
        update_project(
            project=collection_project, cortico_resource_id=collection_cortico_id
        )

    try:
        # Get conversations from Cortico
        user_tokens = current_app.token_storage.get_tokens(user.id)
        cortico_conversations = get_collection_conversations(
            access_token=user_tokens.get("accessToken"),
            collection_id=(collection_project.cortico_id or collection_cortico_id),
            rate_limiter=current_app.rate_limiter,
            refresh_token=user_tokens.get("refreshToken"),
            token_storage=current_app.token_storage,
            user_id=user.id,
        )

        if not cortico_conversations:
            current_app.logger.warning(
                f"No conversations found for collection {collection_project.name}"
            )
            release_lock(
                lock_type=COLLECTION_SYNC_LOCK_TYPE, object_id=collection_cortico_id
            )
            return

        # Check if any conversations need to be synced
        existing_conversations = get_conversations_by_project(collection_project)
        existing_convos_by_cortico_id = {
            conversation.cortico_id: conversation
            for conversation in existing_conversations
        }

        conversations_to_sync = [
            conversation
            for conversation in cortico_conversations
            if conversation_needs_sync(
                local_conversation=existing_convos_by_cortico_id.get(
                    conversation["id"]
                ),
                cortico_last_modified=conversation.get("last_modified"),
            )
        ]

        if not conversations_to_sync:
            current_app.logger.info(
                f"No conversations to sync for {collection_project.name}"
            )
            release_lock(
                lock_type=COLLECTION_SYNC_LOCK_TYPE, object_id=collection_cortico_id
            )
            return

        # Sync conversations, saving to DB after all are done
        conversation_tasks = group(
            get_conversation_data.s(
                user_id=user_id, conversation_cortico_id=conversation["id"]
            )
            for conversation in conversations_to_sync
        )
        chord(conversation_tasks)(
            write_project_conversations.s(project_id=collection_project.id)
        )

    except SessionExpiredError:
        current_app.logger.warning(f"Session expired for user {user_id} during sync")
        db.session.rollback()
        current_app.token_storage.delete_tokens(user_id)
        release_lock(
            lock_type=COLLECTION_SYNC_LOCK_TYPE, object_id=collection_cortico_id
        )
        raise

    except Exception as e:
        current_app.logger.error(
            f"Failed to sync collection {collection_project.cortico_id}: {e}",
            exc_info=True,
        )
        db.session.rollback()
        release_lock(
            lock_type=COLLECTION_SYNC_LOCK_TYPE, object_id=collection_cortico_id
        )


@celery_app.task(  # type: ignore[untyped-decorator]
    autoretry_for=(requests.ConnectionError, requests.Timeout),
    max_retries=5,
    queue="background",  # Low-priority queue
    retry_backoff=True,
    soft_time_limit=1500,  # 25 minutes soft limit
    time_limit=1800,  # 30 minutes hard limit
)
def sync_organization(org_data: dict[str, Any], user_id: int) -> None:
    """
    Sync a single organization and its collections with the Cortico API.

    Args:
        org_data: The organization data to sync
          Assumes this data comes from CCC's database and contains
            name, id, and cortico_id fields
        user_id: The ID of the user to sync the organization for
    """
    name = org_data.get("name")
    org_cortico_id = org_data.get("cortico_id")
    if name is None or org_cortico_id is None:
        current_app.logger.warning(f"Invalid organization data: {org_data}")
        return

    try:
        # Verify user and tokens
        user = get_user_by_id(user_id)
        if not user:
            current_app.logger.error(
                f"User with id {user_id} not found during sync for organization {name}"
            )
            return
        user_tokens = current_app.token_storage.get_tokens(user_id)
        if not user_tokens:
            current_app.logger.error(
                f"User with id {user_id} not found during sync for organization {name}"
            )
            return
    except SessionExpiredError:
        current_app.logger.warning(
            f"Session expired for user {user_id} during org sync"
        )
        current_app.token_storage.delete_tokens(user_id)
        raise
    except Exception as e:
        current_app.logger.error(
            f"Failed to get user tokens for user {user_id}: {e}", exc_info=True
        )
        return

    try:
        # Make sure organization exists
        organization = get_or_create_organization(
            cortico_id=org_cortico_id, organization_name=name
        )
        if organization.cortico_id is None:
            current_app.logger.error(
                f"Organization {name} has no cortico_id, skipping sync"
            )
            return

        # Start organization sync lock
        if not set_lock(
            lock_type=ORGANIZATION_SYNC_LOCK_TYPE,
            object_id=organization.cortico_id,
            timeout=1800,
        ):
            # Sync already in progress, skipping
            return

        # Get collections from Cortico
        user_tokens = current_app.token_storage.get_tokens(user_id)
        collections = get_organization_collections(
            access_token=user_tokens.get("accessToken"),
            organization_id=organization.cortico_id,
            refresh_token=user_tokens.get("refreshToken"),
            token_storage=current_app.token_storage,
            user_id=user_id,
            rate_limiter=current_app.rate_limiter,
        )

        # Sync collections in parallel
        collection_tasks = group(
            sync_collection.s(collection_data, organization.id, user_id)
            for collection_data in collections
        )
        chord(collection_tasks)(release_organization_lock.si(organization.cortico_id))

    except SessionExpiredError:
        current_app.logger.warning(f"Session expired for user {user_id} during sync")
        release_organization_lock(org_cortico_id)
        db.session.rollback()
        raise

    except Exception as e:
        current_app.logger.error(
            f"Failed to sync organization {name}: {e}",
            exc_info=True,
        )
        db.session.rollback()


@celery_app.task(  # type: ignore[untyped-decorator]
    autoretry_for=(requests.ConnectionError, requests.Timeout),
    max_retries=5,
    queue="background",  # Low-priority queue
    retry_backoff=True,
    soft_time_limit=1500,  # 25 minutes soft limit
    time_limit=1800,  # 30 minutes hard limit
)
def sync_user(
    user_id: int,
    user_organizations: list[dict[str, Any]],
    user_roles: list[dict[str, Any]] | None,
) -> None:
    """
    Sync a single user's organizations and roles.
    Assumes user is already verified.

    Args:
        user_id: The ID of the user to sync
        user_organizations: The data of the organizations of the user
        user_roles: The roles of the user
    """
    try:
        # Sync organizations
        organization_tasks = group(
            sync_user_organization_membership.s(organization_data, user_id)
            for organization_data in user_organizations
        )
        organization_tasks.apply_async()

        # Sync roles
        if user_roles:
            role_tasks = group(
                get_role_data.s(role_data, user_id) for role_data in user_roles
            )
            chord(role_tasks)(write_user_roles.s(user_id))

    except Exception as e:
        current_app.logger.error(
            f"Failed to sync user {user_id} roles: {e}", exc_info=True
        )
        db.session.rollback()


@celery_app.task(  # type: ignore[untyped-decorator]
    autoretry_for=(requests.ConnectionError, requests.Timeout),
    max_retries=5,
    queue="background",  # Low-priority queue
    retry_backoff=True,
    soft_time_limit=1500,  # 25 minutes soft limit
    time_limit=1800,  # 30 minutes hard limit
)
def sync_user_organization_membership(
    organization_data: dict[str, Any], user_id: int
) -> None:
    """
    Add a user to an organization's collection projects.

    Args:
        organization_data: The data of the organization to sync
            Assumes this contains name and Cortico ID as id
        user_id: The ID of the user to sync the organization for
    """
    try:
        # Get user
        user = get_user_by_id(user_id)
        if not user:
            current_app.logger.error(f"User with id {user_id} not found")
            return
        user_tokens = current_app.token_storage.get_tokens(user_id)

        # Get organization
        org_name = organization_data.get("name")
        org_cortico_id = organization_data.get("id")
        if not isinstance(org_name, str) or not isinstance(org_cortico_id, int):
            current_app.logger.error(
                "Organization data missing name or id, skipping sync"
            )
            return
        organization = get_or_create_organization(
            cortico_id=org_cortico_id, organization_name=org_name
        )
        if organization.cortico_id is None:
            current_app.logger.error(
                f"Organization {org_name} has no cortico_id, skipping"
            )
            return

        # Get user's organization collections from Cortico API
        collections = get_organization_collections(
            access_token=user_tokens.get("accessToken"),
            organization_id=organization.cortico_id,
            rate_limiter=current_app.rate_limiter,
            refresh_token=user_tokens.get("refreshToken"),
            token_storage=current_app.token_storage,
            user_id=user_id,
        )

        current_app.logger.info(
            f"{len(collections)} collections found for organization "
            f"{organization.cortico_id} ({organization.name})"
        )

        # Add user to collection projects (create project if missing)
        for collection_data in collections:
            raw_cortico_id = collection_data.get("id")
            if raw_cortico_id is None:
                continue
            collection_cortico_id = int(raw_cortico_id)
            collection_cortico_id_projects = get_projects_by_cortico_id(
                collection_cortico_id
            )
            if not collection_cortico_id_projects:
                title = (
                    collection_data.get("title")
                    or f"Collection {collection_cortico_id}"
                )
                description = f"Project for Cortico collection {collection_cortico_id}"
                get_or_create_project(
                    accounts=[user],
                    cortico_resource_type=COLLECTION_RESOURCE_TYPE,
                    cortico_resource_id=collection_cortico_id,
                    description=description,
                    organization=organization,
                    project_name=title,
                )
            else:
                for project in collection_cortico_id_projects:
                    add_user_to_project(project, user)

    except Exception as e:
        current_app.logger.error(
            f"Failed to sync organization {organization_data['name']} "
            f"collections for user {user_id}: {e}",
            exc_info=True,
        )
        db.session.rollback()


@celery_app.task(  # type: ignore[untyped-decorator]
    autoretry_for=(requests.ConnectionError, requests.Timeout),
    max_retries=5,
    queue="background",  # Low-priority queue
    retry_backoff=True,
    soft_time_limit=1500,  # 25 minutes soft limit
    time_limit=1800,  # 30 minutes hard limit
)
def write_project_conversations(
    project_conversation_data: list[dict[str, Any]],
    project_id: int,
) -> None:
    """
    Write the conversations to the project.

    Args:
        project_conversation_data: The list of conversation data to write
        project_id: The CCC ID of the project to write the conversations to
    """
    # Get project
    try:
        collection_project = get_project_by_id(project_id)
        if not collection_project:
            current_app.logger.error(
                f"Collection project with id {project_id} not found, "
                f"cannot save conversation data to DB."
            )
            return
    except Exception as e:
        current_app.logger.error(
            f"Failed to get collection project with id {project_id} "
            f"when saving conversations to DB: {e}",
            exc_info=True,
        )
        return

    # -- Get corpus project if applicable --
    if collection_project.cortico_id is not None:
        corpus_project = get_project_by_resource_type_and_cortico_id(
            CORPUS_RESOURCE_TYPE, collection_project.cortico_id
        )
    else:
        corpus_project = None

    # -- Save conversations to DB --
    try:
        for conversation_data in project_conversation_data:
            try:
                conversation_data["projects"] = (
                    [collection_project, corpus_project]
                    if corpus_project
                    else [collection_project]
                )
                if (
                    not conversation_data.get("title")
                    or not conversation_data.get("recording_platform")
                    or not conversation_data.get("cortico_id")
                ):
                    current_app.logger.warning(
                        f"Invalid conversation data for conversation "
                        f"{conversation_data.get('cortico_id')}: {conversation_data}"
                    )
                    continue
                get_or_create_conversation(**conversation_data)
            except Exception as e:
                current_app.logger.error(
                    f"Failed to save convo"
                    f" {conversation_data.get('cortico_id')} to DB: {e}",
                    exc_info=True,
                )
    except Exception as e:
        current_app.logger.error(
            f"Failed to save conversations to DB: {e}",
            exc_info=True,
        )
    finally:
        release_lock(
            lock_type=COLLECTION_SYNC_LOCK_TYPE,
            object_id=collection_project.cortico_id or project_id,
        )
        current_app.logger.info(
            f"Released collection {collection_project.name}"
            f" ({collection_project.cortico_id}) sync lock."
        )


@celery_app.task(  # type: ignore[untyped-decorator]
    autoretry_for=(requests.ConnectionError, requests.Timeout),
    max_retries=5,
    queue="background",  # Low-priority queue
    retry_backoff=True,
    soft_time_limit=1500,  # 25 minutes soft limit
    time_limit=1800,  # 30 minutes hard limit
)
def write_user_roles(all_role_data: list[dict[str, Any]], user_id: int) -> None:
    """
    Write user roles to the database.
    Assumes role data and nested permission data are already formatted.

    Args:
        all_role_data: The roles to write to the database
        user_id: The ID of the user to write the roles for
    """
    try:
        # Get user
        user = get_user_by_id(user_id)
        if not user:
            current_app.logger.error(f"User with id {user_id} not found during sync")
            return

        for role_data in all_role_data:
            if not role_data:
                continue

            # Get or create role
            permissions = role_data.pop("permissions", [])
            role = get_or_create_role(**role_data)
            add_user_to_role(commit=False, role=role, user=user)

            # Add permissions to role
            for permission_data in permissions:
                permission = get_or_create_permission(**permission_data)
                add_permission_to_role(commit=False, permission=permission, role=role)

        # Single commit for all roles
        db.session.commit()

    except Exception as e:
        current_app.logger.error(
            f"Failed to write roles for user {user_id}: {e}",
            exc_info=True,
        )
        db.session.rollback()
