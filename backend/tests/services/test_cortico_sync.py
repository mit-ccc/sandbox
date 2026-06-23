"""Tests for app.services.cortico_sync."""

from datetime import datetime, timezone
from unittest.mock import MagicMock

from app.services.cortico_sync import (
    conversation_needs_sync,
    get_cortico_resource_data_from_dict,
)


def _make_conversation(
    num_turns: int = 1, last_updated: datetime | None = None
) -> MagicMock:
    """
    Return a minimal mock Conversation object.

    Args:
        num_turns: The number of speaker turns in the conversation
        last_updated: The last updated timestamp of the conversation

    Returns:
        A minimal mock Conversation object
    """
    conv = MagicMock()
    conv.speaker_turns = [MagicMock()] * num_turns
    conv.last_updated = last_updated or datetime(2024, 6, 1, tzinfo=timezone.utc)
    return conv


class TestConversationNeedsSync:
    """
    Test the conversation_needs_sync function, which determines whether
    a local conversation record needs to be refreshed from the Cortico API.
    """

    def test_no_local_record_always_syncs(self) -> None:
        """Returns True when there is no local conversation at all."""
        assert conversation_needs_sync("2024-01-01T00:00:00Z", None) is True

    def test_no_speaker_turns_always_syncs(self) -> None:
        """Returns True when the local conversation has no speaker turns."""
        conv = _make_conversation(num_turns=0)
        assert conversation_needs_sync("2024-01-01T00:00:00Z", conv) is True

    def test_local_is_up_to_date(self) -> None:
        """Returns False when local last_updated >= cortico last_modified."""
        local_time = datetime(2024, 6, 15, tzinfo=timezone.utc)
        conv = _make_conversation(last_updated=local_time)
        assert conversation_needs_sync("2024-06-10T00:00:00Z", conv) is False

    def test_local_is_outdated(self) -> None:
        """Returns True when cortico has a newer timestamp than local."""
        local_time = datetime(2024, 1, 1, tzinfo=timezone.utc)
        conv = _make_conversation(last_updated=local_time)
        assert conversation_needs_sync("2024-06-10T00:00:00Z", conv) is True

    def test_exact_same_timestamp_no_sync(self) -> None:
        """Returns False when timestamps are exactly equal (>= check)."""
        ts = datetime(2024, 6, 10, 12, 0, 0, tzinfo=timezone.utc)
        conv = _make_conversation(last_updated=ts)
        assert conversation_needs_sync("2024-06-10T12:00:00Z", conv) is False

    def test_none_cortico_timestamp_defaults_to_no_sync(self) -> None:
        """Returns False when cortico_last_modified is None (cannot compare)."""
        conv = _make_conversation(num_turns=2)
        assert conversation_needs_sync(None, conv) is False

    def test_invalid_cortico_timestamp_defaults_to_sync(self) -> None:
        """Returns True on unparseable timestamp strings."""
        conv = _make_conversation(num_turns=2)
        assert conversation_needs_sync("not-a-date", conv) is True

    def test_local_has_no_last_updated(self) -> None:
        """Returns False when local record exists but last_updated is None."""
        conv = _make_conversation(num_turns=1)
        conv.last_updated = None
        assert conversation_needs_sync("2024-06-10T00:00:00Z", conv) is False


class TestGetCorticoResourceDataFromDict:
    """
    Test the get_cortico_resource_data_from_dict function, which extracts
    a resource type and numeric ID from an arbitrary API response dictionary.
    """

    def test_collection_type_and_id(self) -> None:
        """Extracts collection resource type and numeric ID."""
        data = {"collection_type": "collection", "collection_id": 42}
        resource, resource_id = get_cortico_resource_data_from_dict(data)
        assert resource == "collection"
        assert resource_id == 42

    def test_corpus_type_and_id(self) -> None:
        """Extracts corpus resource type and numeric ID."""
        data = {"corpus_type": "corpus", "corpus_id": 99}
        resource, resource_id = get_cortico_resource_data_from_dict(data)
        assert resource == "corpus"
        assert resource_id == 99

    def test_type_only_no_id_key(self) -> None:
        """Falls back to resource_type value when no _id key is present."""
        data = {"collection_type": "collection"}
        resource, resource_id = get_cortico_resource_data_from_dict(data)
        assert resource == "collection"
        assert resource_id == 0

    def test_empty_dict_returns_unknown(self) -> None:
        """Returns 'unknown' resource and id=0 for an empty dict."""
        resource, resource_id = get_cortico_resource_data_from_dict({})
        assert resource == "unknown"
        assert resource_id == 0

    def test_none_id_value_is_skipped(self) -> None:
        """A None _id value is treated as absent; falls back to resource_type."""
        data = {"collection_type": "collection", "collection_id": None}
        resource, resource_id = get_cortico_resource_data_from_dict(data)
        assert resource == "collection"
        assert resource_id == 0

    def test_picks_first_non_none_id(self) -> None:
        """Stops at the first non-None _id key (dict insertion order)."""
        data = {"first_id": 10, "second_id": 20}
        resource, resource_id = get_cortico_resource_data_from_dict(data)
        assert resource == "first"
        assert resource_id == 10
