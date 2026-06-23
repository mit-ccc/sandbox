"""Service for syncing Cortico data with the CCC database."""

from datetime import datetime, timezone
from typing import Any

from app.models import Conversation
from app.utils.common import get_default_logger

# Default logger
logger = get_default_logger(__name__)


def conversation_needs_sync(
    cortico_last_modified: str | None,
    local_conversation: Conversation | None,
) -> bool:
    """
    Determine if a conversation needs to be synced.

    Args:
        cortico_last_modified: The last modified timestamp from Cortico
        local_conversation: The local conversation to check

    Returns:
        True if the conversation needs to be synced, False otherwise
    """
    # No local record, needs to be synced
    if local_conversation is None:
        logger.info("No local record, needs sync")
        return True

    conv_id = local_conversation.cortico_id

    # No speaker turns, needs to be synced
    if len(local_conversation.speaker_turns) == 0:
        logger.info(f"Conversation {conv_id}: no speaker turns, needs sync")
        return True

    # No Cortico timestamp; assume our data is current
    if not cortico_last_modified:
        logger.debug(f"Conversation {conv_id}: no Cortico timestamp, skipping sync")
        return False

    # Compare timestamps
    try:
        cortico_last_modified_datetime = datetime.fromisoformat(
            cortico_last_modified.replace("Z", "+00:00")
        )
        if cortico_last_modified_datetime.tzinfo is None:
            cortico_last_modified_datetime = cortico_last_modified_datetime.replace(
                tzinfo=timezone.utc
            )
        if local_conversation.last_updated:
            # DB stores naive datetimes in UTC; make it aware before comparing
            local_last_updated = local_conversation.last_updated.replace(
                tzinfo=timezone.utc
            )
            needs_sync = local_last_updated < cortico_last_modified_datetime
            if needs_sync:
                logger.info(
                    f"Conversation {conv_id}: Cortico modified"
                    f" {cortico_last_modified_datetime}, local last_updated"
                    f" {local_last_updated}, needs sync"
                )
            return needs_sync
        # last_updated is None but speaker turns exist; assume data is current
        logger.debug(f"Conversation {conv_id}: no local last_updated, skipping sync")
        return False
    except (ValueError, TypeError):
        logger.warning(
            f"Conversation {conv_id}: could not parse Cortico timestamp"
            f" {cortico_last_modified!r}, syncing to be safe"
        )

    return True  # Can't parse timestamp, sync to be safe


def get_cortico_resource_data_from_dict(
    data: dict[str, Any],
) -> tuple[str | None, int | None]:
    """
    Extract Cortico resource type and ID from a dictionary.

    Args:
        data: Dictionary containing resource information

    Returns:
        Tuple of (resource_type, resource_id)
    """
    resource = None
    resource_cortico_id = None
    resource_type = None

    # Look for resource type and ID
    for key, value in data.items():
        if key.endswith("_type"):
            resource_type = value
        elif key.endswith("_id") and value:
            resource = key[:-3]  # Remove "_id" suffix
            resource_cortico_id = value
            break

    # Use resource type if no specific resource found
    if not resource:
        resource = resource_type or "unknown"
        resource_cortico_id = 0

    return resource, resource_cortico_id
