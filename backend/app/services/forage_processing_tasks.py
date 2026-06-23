"""Celery tasks for processing Forage data."""

import os
from datetime import datetime, timezone

import requests
from celery import chain, chord, group
from flask import current_app
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from app import db
from app.celery import celery_app
from app.dbutils.accounts import create_or_update_user, get_user_by_email
from app.dbutils.conversations import (
    delete_conversation,
    delete_conversation_speaker_turns,
    get_conversation_by_id,
    get_or_create_speaker_turn,
)
from app.dbutils.projects import (
    delete_project,
    get_or_create_organization,
    get_or_create_project,
    get_organization_by_id,
    get_project_by_id,
    get_project_by_id_with_conversations,
    get_project_by_name,
    get_projects_by_organization_id,
    get_projects_by_organization_id_with_conversations,
    update_project,
)
from app.errors import SessionExpiredError
from app.models import forage_query_corpus
from app.services.cortico_sync_tasks import (
    get_conversation_data,
    write_project_conversations,
)
from app.services.embeddings import build_faiss_index
from app.utils.common import (
    COLLECTION_RESOURCE_TYPE,
    CORPUS_RESOURCE_TYPE,
    release_lock,
    set_lock,
)
from app.utils.cortico import get_cortico_conversation_by_id
from app.utils.forage import get_public_conversation_ids

from .forage import bump_cache_version

# Forage processing constant
CORPUS_PROCESSING_LOCK_TYPE = "forage-corpus-processing"

# Public corpus constants
PUBLIC_CORPUS_CORTICO_ID = -1
PUBLIC_CORPUS_NAME = "Public Cortico Conversations"
PUBLIC_CORPUS_DESCRIPTION = "Corpus project for public Cortico conversations"
PUBLIC_CORPUS_USER_EMAIL = os.environ.get("PUBLIC_CORPUS_EMAIL")
PUBLIC_CORPUS_USER_FIRST_NAME = "Public"
PUBLIC_CORPUS_USER_LAST_NAME = "Conversations"


@celery_app.task(  # type: ignore[untyped-decorator]
    autoretry_for=(requests.ConnectionError, requests.Timeout, OperationalError),
    max_retries=5,
    queue="background",  # Low-priority queue
    retry_backoff=True,
    soft_time_limit=3000,  # 50 minutes soft limit
    time_limit=3600,  # 60 minutes hard limit
)
def process_organization(organization_id: int, user_id: int) -> None:
    """
    Process additional organization data required for Forage.

    Args:
        organization_id: The CCC ID of the organization to process data for
        user_id: The ID of the user to process data for
    """
    organization = get_organization_by_id(organization_id)
    if not organization:
        current_app.logger.error(f"Organization with id {organization_id} not found")
        return

    current_app.logger.info(
        f"Processing Forage data for organization {organization.name}"
    )

    try:
        projects = get_projects_by_organization_id_with_conversations(organization.id)
        corpora_by_cortico_id = {
            project.cortico_id: project
            for project in projects
            if project.cortico_resource_type == CORPUS_RESOURCE_TYPE
        }
        collection_projects = [
            project
            for project in projects
            if project.cortico_resource_type == COLLECTION_RESOURCE_TYPE
        ]

        for collection_project in collection_projects:
            corpus_project = corpora_by_cortico_id.get(collection_project.cortico_id)
            if corpus_project:
                # Add missing conversations to corpus project
                missing_conversations = [
                    conversation
                    for conversation in collection_project.conversations
                    if conversation not in corpus_project.conversations
                ]
                update_project(
                    accounts=collection_project.accounts,
                    conversations=missing_conversations,
                    parent_project=collection_project,
                    processing=True,
                    project=corpus_project,
                )
            else:
                # Create project for corpus
                corpus_project = get_or_create_project(
                    accounts=collection_project.accounts,
                    conversations=collection_project.conversations,
                    cortico_resource_id=collection_project.cortico_id,
                    cortico_resource_type=CORPUS_RESOURCE_TYPE,
                    description=(
                        f"Corpus project for Cortico collection "
                        f"{collection_project.cortico_id}"
                    ),
                    organization=organization,
                    parent_project=collection_project,
                    processing=True,
                    project_name=collection_project.name,
                )

            sync_and_process_corpus.delay(corpus_project.id, user_id)

    except Exception as e:
        current_app.logger.error(
            f"Failed to process Forage data for organization {organization.name}: {e}",
            exc_info=True,
        )


@celery_app.task(  # type: ignore[untyped-decorator]
    autoretry_for=(requests.ConnectionError, requests.Timeout, SQLAlchemyError),
    max_retries=3,
    queue="background",  # Low-priority queue
    retry_backoff=True,
    soft_time_limit=540,  # 9 minutes soft limit
    time_limit=600,  # 10 minutes hard limit
)
def remove_organization(organization_id: int) -> None:
    """
    Remove an organization's access to Forage by deleting the additional corpus project.

    Args:
        organization_id: The CCC ID of the organization to remove access for
    """
    current_app.logger.info(f"Removing organization {organization_id} from Forage")
    projects = get_projects_by_organization_id(organization_id)
    corpora = [
        project
        for project in projects
        if project.cortico_resource_type == CORPUS_RESOURCE_TYPE
    ]
    for corpus_project in corpora:
        if corpus_project.parent_project_id is not None:
            parent_linked = db.select(forage_query_corpus.c.forage_query_id).where(
                forage_query_corpus.c.project_id == corpus_project.parent_project_id
            )
            db.session.execute(
                forage_query_corpus.update()
                .where(forage_query_corpus.c.project_id == corpus_project.id)
                .where(forage_query_corpus.c.forage_query_id.not_in(parent_linked))
                .values(project_id=corpus_project.parent_project_id)
            )
        delete_project(corpus_project.id)


@celery_app.task(  # type: ignore[untyped-decorator]
    autoretry_for=(requests.ConnectionError, requests.Timeout),
    max_retries=3,
    queue="background",
    retry_backoff=True,
    soft_time_limit=1500,  # 25 minutes soft limit
    time_limit=1800,  # 30 minutes hard limit
)
def sync_conversation_snippets(
    conversation_id: int, user_id: int, api_key: str | None = None
) -> None:
    """
    Fetch snippets for one conversation and create speaker turns.

    Args:
        conversation_id: The CCC ID of the conversation to sync snippets for
        user_id: The ID of the user to sync snippets for
        api_key: Optional API key; when provided, bypasses user token auth
    """
    conversation = get_conversation_by_id(conversation_id)
    if not conversation or not conversation.cortico_id:
        return

    if api_key is not None:
        snippet_data_kwargs: dict = {
            "api_key": api_key,
            "rate_limiter": current_app.rate_limiter,
        }
    else:
        user_tokens = current_app.token_storage.get_tokens(user_id)
        if not user_tokens:
            return
        snippet_data_kwargs = {
            "access_token": user_tokens.get("accessToken"),
            "refresh_token": user_tokens.get("refreshToken"),
            "token_storage": current_app.token_storage,
            "user_id": user_id,
            "rate_limiter": current_app.rate_limiter,
        }

    try:
        cortico_conversation_list = get_cortico_conversation_by_id(
            conversation.cortico_id, **snippet_data_kwargs
        )
    except requests.exceptions.HTTPError as e:
        status = e.response.status_code if e.response is not None else None
        if status == 404:
            current_app.logger.warning(
                f"Conversation {conversation.cortico_id} returned 404, deleting from DB"
            )
            delete_conversation(conversation)
        else:
            current_app.logger.warning(
                f"Conversation {conversation.cortico_id} returned {status}, skipping"
            )
        return

    if not cortico_conversation_list:
        current_app.logger.warning(
            f"Conversation {conversation.cortico_id} returned empty response, skipping"
        )
        return

    cortico_conversation = cortico_conversation_list[0]

    highlights = cortico_conversation.get("highlights") or []
    snippet_to_highlights: dict[int, list[int]] = {}
    for h in highlights:
        for s in h["snippets"]:
            existing = snippet_to_highlights.get(s["id"], [])
            snippet_to_highlights[s["id"]] = existing + [h["id"]]

    try:
        snippet_data = cortico_conversation.get("snippets", [])
        if not snippet_data:
            # No snippets found, delete conversation
            current_app.logger.warning(
                f"Conversation {conversation.cortico_id} has no snippets,"
                " deleting from DB"
            )
            delete_conversation(conversation)
            return

        # Delete speaker turns for snippets that are no longer in the conversation
        cortico_snippet_ids = {snippet["id"] for snippet in snippet_data}
        delete_conversation_speaker_turns(
            conversation, cortico_snippet_ids, commit=False
        )

        for snippet in snippet_data:
            get_or_create_speaker_turn(
                commit=False,
                conversation=conversation,
                cortico_id=snippet["id"],
                index_in_conversation=snippet.get("index_in_conversation", 0),
                speaker_name=snippet.get("speaker_name") or "Unknown",
                words_dict=snippet.get("words", []),
                highlights=snippet_to_highlights.get(snippet["id"], []),
            )
        if not conversation.last_updated:
            conversation.last_updated = datetime.now(timezone.utc).replace(tzinfo=None)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        current_app.logger.warning(
            f"Failed snippets for conversation {conversation_id}: {e}"
        )
        return


@celery_app.task(  # type: ignore[untyped-decorator]
    autoretry_for=(requests.ConnectionError, requests.Timeout),
    max_retries=5,
    queue="background",  # Low-priority queue
    retry_backoff=True,
    soft_time_limit=1500,  # 25 minutes soft limit
    time_limit=1800,  # 30 minutes hard limit
)
def sync_and_process_corpus(
    corpus_project_id: int, user_id: int, api_key: str | None = None
) -> None:
    """
    Sync snippets for a given corpus project and then process the corpus.

    Args:
        corpus_project_id: The CCC ID of the corpus project to sync and process
        user_id: The ID of the user to sync and process data for
        api_key: Optional API key; when provided, bypasses user token auth
    """
    current_app.logger.info(f"Syncing and processing corpus {corpus_project_id}")

    corpus_project = get_project_by_id(corpus_project_id)
    if not corpus_project:
        current_app.logger.error(
            f"Corpus project with CCC ID {corpus_project_id} not found"
        )
        return

    if not corpus_project.conversations:
        current_app.logger.warning(
            f"No conversations found for corpus {corpus_project.name}, skipping."
        )
        return

    current_app.logger.info(f"Processing corpus {corpus_project.name}")
    if not corpus_project.processing:
        update_project(processing=True, project=corpus_project)

    # Start corpus processing lock
    if not set_lock(
        lock_type=CORPUS_PROCESSING_LOCK_TYPE, object_id=corpus_project.id, timeout=1800
    ):
        # Processing already in progress, skipping
        return

    # Run snippet sync in parallel, then embed/build index
    snippet_tasks = group(
        sync_conversation_snippets.s(
            conversation_id=conversation.id, user_id=user_id, api_key=api_key
        )
        for conversation in corpus_project.conversations
    )
    try:
        chord(snippet_tasks)(process_corpus.si(corpus_project_id))
    except Exception:
        release_lock(CORPUS_PROCESSING_LOCK_TYPE, corpus_project.id)
        raise


@celery_app.task(  # type: ignore[untyped-decorator]
    autoretry_for=(requests.ConnectionError, requests.Timeout),
    max_retries=5,
    queue="background",  # Low-priority queue
    retry_backoff=True,
    soft_time_limit=1500,  # 25 minutes soft limit
    time_limit=1800,  # 30 minutes hard limit
)
def sync_public_conversations(user_id: int) -> None:
    """
    Sync public Cortico conversations.

    Args:
        user_id: The ID of the user requesting the sync
    """
    # -- Start public conversations sync lock --
    if not set_lock(
        lock_type=CORPUS_PROCESSING_LOCK_TYPE,
        object_id=PUBLIC_CORPUS_CORTICO_ID,
        timeout=1800,
    ):
        # Processing already in progress, skipping
        return

    current_app.logger.info("Syncing public Cortico conversations")
    try:
        # Create public corpus project/org/account if it doesn't exist
        public_corpus_project = get_project_by_name(PUBLIC_CORPUS_NAME)
        if not public_corpus_project:
            if not PUBLIC_CORPUS_USER_EMAIL:
                raise ValueError("PUBLIC_CORPUS_EMAIL environment variable is required")
            public_user = get_user_by_email(PUBLIC_CORPUS_USER_EMAIL)
            if not public_user:
                current_app.logger.info("Creating public user.")
                public_user = create_or_update_user(
                    PUBLIC_CORPUS_USER_EMAIL,
                    PUBLIC_CORPUS_CORTICO_ID,
                    PUBLIC_CORPUS_USER_FIRST_NAME,
                    PUBLIC_CORPUS_USER_LAST_NAME,
                )
            current_app.logger.info("Creating public corpus organization and project.")
            public_corpus_org = get_or_create_organization(
                cortico_id=PUBLIC_CORPUS_CORTICO_ID,
                organization_name=PUBLIC_CORPUS_NAME,
            )
            public_corpus_project = get_or_create_project(
                project_name=PUBLIC_CORPUS_NAME,
                organization=public_corpus_org,
                accounts=[public_user],
                description=PUBLIC_CORPUS_DESCRIPTION,
                cortico_resource_type=CORPUS_RESOURCE_TYPE,
                cortico_resource_id=PUBLIC_CORPUS_CORTICO_ID,
            )

        # Get public conversation IDs
        public_conversation_ids = get_public_conversation_ids()

        # Chain db write and corpus processing
        final_task_chain = chain(
            write_project_conversations.s(public_corpus_project.id),
            sync_and_process_corpus.si(
                corpus_project_id=public_corpus_project.id, user_id=user_id
            ),
        )

        # Sync conversations in parallel
        conversation_tasks = group(
            get_conversation_data.s(
                conversation_cortico_id=conversation_id, user_id=user_id
            )
            for conversation_id in public_conversation_ids
        )
        chord(conversation_tasks)(final_task_chain)

    except SessionExpiredError:
        current_app.logger.warning(f"Session expired for user {user_id} during sync")
        current_app.token_storage.delete_tokens(user_id)
        raise

    except Exception as e:
        current_app.logger.error(f"Failed to sync public conversations: {e}")
        raise

    finally:
        release_lock(
            lock_type=CORPUS_PROCESSING_LOCK_TYPE, object_id=PUBLIC_CORPUS_CORTICO_ID
        )


@celery_app.task(  # type: ignore[untyped-decorator]
    queue="background",
    autoretry_for=(requests.ConnectionError, requests.Timeout, SQLAlchemyError),
    max_retries=3,
    retry_backoff=True,
    time_limit=14400,  # 240 minutes hard limit
    soft_time_limit=13800,  # 230 minutes soft limit
)
def process_corpus(corpus_project_id: int) -> None:
    """
    Process a corpus by calculating embeddings and building a FAISS index.

    Args:
        corpus_project_id: The CCC ID of the corpus project to process
    """
    corpus_project = get_project_by_id_with_conversations(corpus_project_id)
    if not corpus_project:
        current_app.logger.error(f"Corpus project {corpus_project_id} not found")
        return

    try:
        build_faiss_index(corpus_project=corpus_project)
        bump_cache_version(corpus_project.id)
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        for conversation in corpus_project.conversations:
            conversation.last_updated = now
        db.session.commit()
        current_app.logger.info(f"Successfully processed corpus {corpus_project.name}")
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(
            f"Failed embeddings/index for {corpus_project.name}: {e}",
            exc_info=True,
        )
    finally:
        try:
            current_app.logger.info(
                f"Updating project {corpus_project.name} to not processing"
            )
            update_project(processing=False, project=corpus_project)
            current_app.logger.info(f"Releasing lock for {corpus_project.name}")
            release_lock(
                lock_type=CORPUS_PROCESSING_LOCK_TYPE, object_id=corpus_project.id
            )
        except Exception as e:
            current_app.logger.error(
                f"Failed to release lock for {corpus_project.name}: {e}"
            )
