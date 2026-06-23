"""Tests for app.utils.forage."""

import re
from datetime import datetime
from typing import Any

from flask import Flask

from app.utils.common import (
    CORPUS_RESOURCE_TYPE,
    convert_results_to_csv,
    replace_commas,
)
from app.utils.forage import (
    _format_conversation_date,
    chunks,
    format_results,
    get_help_text,
    get_openai_api_key,
    get_public_conversation_ids,
    playback_link,
    youtube_link,
)


class TestPlaybackLink:
    """Test the playback link (Cortico)."""

    def test_returns_cortico_url(self) -> None:
        """Should return Cortico URL."""
        assert (
            playback_link(123, 45.5) == "https://app.cortico.ai/conversation/123?t=45.5"
        )

    def test_string_conv_id(self) -> None:
        """String conversation id should still work."""
        assert (
            playback_link("abc", 0.0) == "https://app.cortico.ai/conversation/abc?t=0.0"
        )

    def test_zero_start_time(self) -> None:
        """No start time should start at begining."""
        link = playback_link(1, 0)
        assert "t=0" in link


class TestYoutubeLink:
    """Test the YouTube playback link."""

    def test_returns_youtube_url(self) -> None:
        """Should return YouTube URL."""
        assert (
            youtube_link("dQw4w9WgXcQ", 30.0)
            == "https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=30.0"
        )

    def test_zero_start_time(self) -> None:
        """No start time should start at begining."""
        link = youtube_link("abc123", 0.0)
        assert "t=0.0" in link


class TestReplaceCommas:
    """Test the comma replacer function."""

    _PATTERN = re.compile(r"\(\[[^\]]+\](, \[[^\]]+\])*\)")

    def _match(self, text: str) -> re.Match:
        """
        Search for matches in given text.

        Args:
            text (str): text to search

        Returns:
            re.Match: the matches
        """
        m = self._PATTERN.match(text)
        assert m is not None, f"Pattern did not match: {text!r}"
        return m

    def test_removes_parens_and_commas(self) -> None:
        """Should remove commas and parentheses."""
        result = replace_commas(self._match("([1], [2], [3])"))
        assert "(" not in result
        assert ")" not in result
        assert "," not in result

    def test_single_citation(self) -> None:
        """Citations (square brackets) should still work."""
        result = replace_commas(self._match("([1])"))
        assert result == "[1]"

    def test_two_citations_preserves_brackets(self) -> None:
        """Multiple citations should be preserved."""
        result = replace_commas(self._match("([1], [2])"))
        assert "[1]" in result
        assert "[2]" in result


class TestChunks:
    """Test chunking."""

    def test_even_split(self) -> None:
        assert list(chunks([1, 2, 3, 4], 2)) == [[1, 2], [3, 4]]

    def test_uneven_split(self) -> None:
        assert list(chunks([1, 2, 3, 4, 5], 2)) == [[1, 2], [3, 4], [5]]

    def test_chunk_larger_than_list(self) -> None:
        assert list(chunks([1, 2], 10)) == [[1, 2]]

    def test_empty_list(self) -> None:
        assert list(chunks([], 5)) == []

    def test_chunk_size_one(self) -> None:
        assert list(chunks([1, 2, 3], 1)) == [[1], [2], [3]]


class TestConvertResultsToCsv:
    """Test converting results to CSV."""

    def test_returns_bytes(self) -> None:
        """Should return bytes."""
        csv_bytes = convert_results_to_csv([{"a": 1}])
        assert isinstance(csv_bytes, bytes)

    def test_contains_header_columns(self) -> None:
        """Each column should start with the header."""
        csv_bytes = convert_results_to_csv([{"speaker": "Alice", "content": "Hello"}])
        decoded = csv_bytes.decode("utf-8")
        assert "speaker" in decoded
        assert "content" in decoded

    def test_contains_row_values(self) -> None:
        """Value rows should be preserved."""
        csv_bytes = convert_results_to_csv(
            [{"speaker": "Alice", "content": "Hello world"}]
        )
        decoded = csv_bytes.decode("utf-8")
        assert "Alice" in decoded
        assert "Hello world" in decoded

    def test_empty_results(self) -> None:
        """No results should still create CSV."""
        csv_bytes = convert_results_to_csv([])
        assert isinstance(csv_bytes, bytes)


class TestFormatConversationDate:
    """Test formatting the date of the conversation."""

    def test_string_start_time(self) -> None:
        """String should be the same."""
        assert _format_conversation_date({"start_time": "2024-01-15"}) == "2024-01-15"

    def test_datetime_start_time(self) -> None:
        """Datetime should still work."""
        result = _format_conversation_date({"start_time": datetime(2024, 3, 20)})
        assert result == "2024-03-20"

    def test_falls_back_to_last_updated(self) -> None:
        """If no start_time should use last_updated."""
        assert _format_conversation_date({"last_updated": "2024-02-10"}) == "2024-02-10"

    def test_prefers_start_time_over_last_updated(self) -> None:
        """Both start and last updated should return start date."""
        conv_info = {"start_time": "2024-01-01", "last_updated": "2024-06-01"}
        assert _format_conversation_date(conv_info) == "2024-01-01"

    def test_empty_dict_returns_empty_string(self) -> None:
        """No data should return empty string."""
        assert _format_conversation_date({}) == ""


class TestGetHelpText:
    """Test the help text generator."""

    def test_returns_speaker_intro_when_present(self) -> None:
        """If speaker intro, should return it."""
        res = {"speaker_intro": "Alice is a community leader."}
        assert get_help_text(res) == "Alice is a community leader."

    def test_returns_context_when_no_intro(self) -> None:
        """If no speaker intro, should return context."""
        res = {
            "prev_speaker_name": "Bob",
            "prev_content": "Previous text",
            "next_speaker_name": "Carol",
            "next_content": "Next text",
        }
        result = get_help_text(res)
        assert result is not None
        assert "Bob" in result
        assert "Carol" in result

    def test_returns_none_when_neither_present(self) -> None:
        """No data should return None."""
        assert get_help_text({}) is None

    def test_empty_speaker_intro_falls_through_to_context(self) -> None:
        """Empty speaker intro should return context."""
        res = {
            "speaker_intro": "",
            "prev_speaker_name": "Bob",
            "prev_content": "text",
            "next_speaker_name": "Carol",
            "next_content": "text",
        }
        result = get_help_text(res)
        assert result is not None
        assert "Bob" in result


class TestFormatResults:
    """Test the result formatter."""

    def _base_result(self, conversation_id: int = 10) -> dict[str, Any]:
        """
        Build the base result.

        Args:
            conversation_id (int, optional): the conversation id (defaults to 10)

        Returns:
            dict[str, any]: the result
        """
        return {
            "res_idx": 1,
            "speaker_name": "Alice",
            "content": "Hello world",
            "conversation_id": conversation_id,
            "audio_start_offset": 5.0,
            "distance": 0.3,
            CORPUS_RESOURCE_TYPE: "test_corpus",
        }

    def test_enriches_with_conversation_metadata(self) -> None:
        """Formatting should add metadata."""
        corpus_data = {
            "conversations": {
                10: {"title": "Community Forum", "start_time": "2024-03-01"}
            }
        }
        formatted = format_results(corpus_data, [self._base_result()])
        assert len(formatted) == 1
        assert formatted[0]["speaker_name"] == "Alice"
        assert formatted[0]["conversation_title"] == "Community Forum"
        assert formatted[0]["start_time"] == "2024-03-01"
        assert "cortico.ai" in formatted[0]["playback_link"]

    def test_missing_conversation_uses_fallback_values(self) -> None:
        """Unknown conversation ID falls back to 'Unknown' title/date."""
        formatted = format_results({}, [self._base_result(999)])
        assert formatted[0]["conversation_title"] == "Unknown"
        assert formatted[0]["start_time"] == "Unknown Date"

    def test_none_corpus_data_uses_fallback_values(self) -> None:
        """None corpus_data is handled gracefully without raising."""
        formatted = format_results(None, [self._base_result()])
        assert len(formatted) == 1
        assert formatted[0]["conversation_title"] == "Unknown"
        assert formatted[0]["start_time"] == "Unknown Date"

    def test_playback_link_included(self) -> None:
        """Every result gets a playback_link regardless of corpus data."""
        formatted = format_results(None, [self._base_result()])
        assert "playback_link" in formatted[0]
        assert "cortico.ai" in formatted[0]["playback_link"]

    def test_empty_results(self) -> None:
        """Empty data should create empty results."""
        formatted = format_results({}, [])
        assert formatted == []


class TestGetPublicConversationIds:
    """Test retrieving public donversation ids."""

    def test_returns_a_list(self) -> None:
        """Should be a list."""
        ids = get_public_conversation_ids()
        assert isinstance(ids, list)

    def test_contains_integers(self) -> None:
        """Should contain ints."""
        ids = get_public_conversation_ids()
        assert all(isinstance(i, int) for i in ids)


class TestGetOpenaiApiKey:
    """Test getting OpenAI API key."""

    def test_returns_string_from_secret(self, app: Flask) -> None:
        """Returns the API key string from the mocked secrets manager."""
        key = get_openai_api_key()
        assert isinstance(key, str)
        assert len(key) > 0
        assert len(key) > 0
