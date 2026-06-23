"""Common Celery tasks for the backend."""

from typing import Any

import requests
from flask import current_app

from app.celery import celery_app
from app.dbutils.projects import get_organization_by_id_with_projects
from app.services.common import process_new_organization_tools
from app.utils.common import (
    COLLECTION_RESOURCE_TYPE,
    COLLECTION_SYNC_LOCK_TYPE,
    ORGANIZATION_SYNC_LOCK_TYPE,
    is_lock_in_progress,
)


@celery_app.task(
    bind=True,
    autoretry_for=(requests.ConnectionError, requests.Timeout),
    default_retry_delay=30,
    max_retries=60,
    queue="background",  # Low-priority queue
    retry_backoff=True,
)  # type: ignore[untyped-decorator]
def process_org_tools_wait_for_unlock(
    self: Any, organization_id: int, tool_names: list[str], user_id: int
) -> None:
    """
    Wait for an organization/its collection's lock(s)
    to be released before processing tool(s).

    Args:
        organization_id: The CCC ID of the organization to wait for
        tool_names: The names of the tools to process
        user_id: The ID of the user to process tools for
    """
    # Get organization from database
    organization = get_organization_by_id_with_projects(organization_id)
    if organization is None or organization.cortico_id is None:
        current_app.logger.error(
            f"Organization {organization_id} not found or missing cortico_id"
        )
        return

    # Check organization lock
    if is_lock_in_progress(
        lock_type=ORGANIZATION_SYNC_LOCK_TYPE, object_id=organization.cortico_id
    ):
        current_app.logger.info(
            f"Organization {organization.cortico_id} locked, retrying..."
        )
        raise self.retry()

    # Get collection Cortico IDs
    collection_cortico_ids = [
        project.cortico_id
        for project in organization.projects
        if project.cortico_resource_type == COLLECTION_RESOURCE_TYPE
        and project.cortico_id is not None
    ]

    # Check if lock is in progress for any collection
    for collection_cortico_id in collection_cortico_ids:
        if is_lock_in_progress(
            lock_type=COLLECTION_SYNC_LOCK_TYPE, object_id=collection_cortico_id
        ):
            current_app.logger.info(
                f"Collection {collection_cortico_id} locked, retrying..."
            )
            raise self.retry()

    # All locks are released, process tools
    process_new_organization_tools(
        added_tools=tool_names, organization_id=organization_id, user_id=user_id
    )
