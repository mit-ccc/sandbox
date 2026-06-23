"""Celery tasks for the nightly Cortico data sync."""

from typing import Any

import requests
from celery import chain, chord, group
from flask import current_app

from app import db
from app.celery import celery_app
from app.dbutils.conversations import delete_conversation, get_conversations_by_project
from app.dbutils.projects import (
    get_or_create_project,
    get_organization_by_cortico_id,
    get_organization_by_id,
    get_organizations_by_tool_name,
    get_project_by_resource_type_and_cortico_id,
)
from app.services.cortico_sync import conversation_needs_sync
from app.services.cortico_sync_tasks import (
    get_conversation_data,
    release_organization_lock,
    write_project_conversations,
)
from app.services.forage_processing_tasks import sync_and_process_corpus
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
    get_cortico_api_key,
    get_organization_collections,
)


@celery_app.task(  # type: ignore[untyped-decorator]
    queue="background",
    time_limit=300,  # 5 minutes hard limit
    soft_time_limit=240,  # 4 minutes soft limit
)
def nightly_cortico_sync() -> None:
    """
    Entry point for the nightly Cortico sync.

    Fetches all organizations with the "forage" tool from the database and
    dispatches a nightly_sync_organization task for each one, authenticated
    via API key.
    """
    try:
        api_key = get_cortico_api_key()
    except Exception as e:
        current_app.logger.error(
            f"Nightly sync aborted: failed to retrieve API key: {e}"
        )
        return

    orgs = get_organizations_by_tool_name("Forage")
    current_app.logger.info(
        f"Starting nightly Cortico sync for {len(orgs)} organizations"
    )
    for org in orgs:
        nightly_sync_organization.delay(
            {"name": org.name, "cortico_id": org.cortico_id},
            api_key,
        )


@celery_app.task(  # type: ignore[untyped-decorator]
    queue="background",
    autoretry_for=(requests.ConnectionError, requests.Timeout),
    max_retries=5,
    retry_backoff=True,
    time_limit=300,  # 5 minutes hard limit
    soft_time_limit=240,  # 4 minutes soft limit
)
def nightly_sync_organization(org_data: dict[str, Any], api_key: str) -> None:
    """
    Sync all collections for one organization using an API key.

    Args:
        org_data: Dict with name and cortico_id of the organization
        api_key: Cortico API key for authentication
    """
    name = org_data.get("name")
    org_cortico_id = org_data.get("cortico_id")
    if not org_cortico_id:
        current_app.logger.warning(f"Invalid org data for nightly sync: {org_data}")
        return

    try:
        organization = get_organization_by_cortico_id(org_cortico_id)
        if not organization:
            current_app.logger.error(
                f"Organization {org_cortico_id} not found"
                f" during nightly organization sync"
            )
            return

        if not set_lock(ORGANIZATION_SYNC_LOCK_TYPE, org_cortico_id, 3600):
            current_app.logger.info(
                f"Organization {org_cortico_id} already locked, skipping sync"
            )
            return

        collections = get_organization_collections(
            org_cortico_id,
            api_key=api_key,
            rate_limiter=current_app.rate_limiter,
        )
        collection_tasks = group(
            nightly_sync_collection.s(organization.id, collection, api_key)
            for collection in collections
        )
        chord(collection_tasks)(release_organization_lock.si(organization.cortico_id))

    except Exception as e:
        current_app.logger.error(
            f"Nightly sync failed for organization {name}: {e}", exc_info=True
        )
        if org_cortico_id:
            release_lock(ORGANIZATION_SYNC_LOCK_TYPE, org_cortico_id)
        db.session.rollback()


@celery_app.task(  # type: ignore[untyped-decorator]
    queue="background",
    autoretry_for=(requests.ConnectionError, requests.Timeout),
    max_retries=5,
    retry_backoff=True,
    time_limit=14400,  # 240 minutes hard limit
    soft_time_limit=13800,  # 230 minutes soft limit
)
def nightly_sync_collection(
    organization_id: int, collection_data: dict[str, Any], api_key: str
) -> None:
    """
    Sync a single collection's conversations using an API key, then trigger
    corpus processing (snippet sync, re-embedding, re-indexing) if anything changed.

    Args:
        organization_id: The CCC database ID of the organization
        collection_data: Collection data from Cortico API
        api_key: Cortico API key for authentication
    """
    collection_cortico_id = collection_data.get("id")
    title = collection_data.get("title")
    if collection_cortico_id is None or not title:
        current_app.logger.warning(
            f"Invalid collection data for nightly sync: {collection_data}"
        )
        return

    if not set_lock(COLLECTION_SYNC_LOCK_TYPE, collection_cortico_id, 1800):
        current_app.logger.info(
            f"Collection {collection_cortico_id} already locked, skipping sync"
        )
        return

    try:
        organization = get_organization_by_id(organization_id)
        if not organization:
            current_app.logger.error(
                f"Organization {organization_id} not found"
                f" during nightly collection sync"
            )
            release_lock(COLLECTION_SYNC_LOCK_TYPE, collection_cortico_id)
            return

        # Get collection project
        collection_project = get_project_by_resource_type_and_cortico_id(
            COLLECTION_RESOURCE_TYPE, collection_cortico_id
        )
        if collection_project is None:
            current_app.logger.info(
                f"Creating collection project for collection {collection_cortico_id}..."
            )
            description = f"Project for Cortico collection {collection_cortico_id}"
            collection_project = get_or_create_project(
                project_name=title,
                organization=organization,
                accounts=[],
                description=description,
                cortico_resource_type=COLLECTION_RESOURCE_TYPE,
                cortico_resource_id=collection_cortico_id,
            )
            current_app.logger.info(
                f"Creating corpus project for collection {collection_cortico_id}..."
            )

        # Get corpus project
        corpus_project = get_project_by_resource_type_and_cortico_id(
            CORPUS_RESOURCE_TYPE, collection_cortico_id
        )
        if corpus_project is None:
            description = (
                f"Corpus project for Cortico collection {collection_cortico_id}"
            )
            corpus_project = get_or_create_project(
                project_name=collection_project.name,
                organization=organization,
                accounts=collection_project.accounts,
                description=description,
                cortico_resource_type=CORPUS_RESOURCE_TYPE,
                cortico_resource_id=collection_cortico_id,
                parent_project=collection_project,
                conversations=collection_project.conversations,
            )

        cortico_conversations = get_collection_conversations(
            collection_project.cortico_id or collection_cortico_id,
            api_key=api_key,
            rate_limiter=current_app.rate_limiter,
        )
        if not cortico_conversations:
            current_app.logger.info(
                f"No conversations found for collection {title} during nightly sync"
            )
            release_lock(COLLECTION_SYNC_LOCK_TYPE, collection_cortico_id)
            return

        existing_conversations = get_conversations_by_project(collection_project)
        existing_convos_by_cortico_id = {
            conversation.cortico_id: conversation
            for conversation in existing_conversations
        }

        cortico_conversation_ids = {c["id"] for c in cortico_conversations}
        for conversation in existing_conversations:
            if conversation.cortico_id not in cortico_conversation_ids:
                current_app.logger.info(
                    f"Conversation {conversation.cortico_id} no longer in collection"
                    f" {title}, deleting from DB"
                )
                delete_conversation(conversation)

        conversations_to_sync = [
            conversation
            for conversation in cortico_conversations
            if conversation_needs_sync(
                cortico_last_modified=conversation.get("last_modified"),
                local_conversation=existing_convos_by_cortico_id.get(
                    conversation["id"]
                ),
            )
        ]

        if not conversations_to_sync:
            current_app.logger.info(
                f"No conversations to sync for collection {title} during nightly sync"
            )
            # Still rebuild the index if it's missing
            if corpus_project and corpus_project.faiss_index is None:
                current_app.logger.info(
                    f"Corpus {title} has no index, triggering processing."
                )
                sync_and_process_corpus.delay(corpus_project.id, 0, api_key)
            release_lock(COLLECTION_SYNC_LOCK_TYPE, collection_cortico_id)
            return

        conversation_tasks = group(
            get_conversation_data.s(0, conversation["id"], api_key)
            for conversation in conversations_to_sync
        )
        chord(conversation_tasks)(
            chain(
                write_project_conversations.s(collection_project.id),
                sync_and_process_corpus.si(corpus_project.id, 0, api_key),
            )
        )

    except Exception as e:
        current_app.logger.error(
            f"Nightly sync failed for collection {title}: {e}", exc_info=True
        )
        release_lock(COLLECTION_SYNC_LOCK_TYPE, collection_cortico_id)
        db.session.rollback()
