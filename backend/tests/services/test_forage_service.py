"""
Tests for app.services.forage, which has deterministic helper
functions that contain the core Forage search logic.
"""

from datetime import datetime
from typing import Any, cast
from unittest.mock import MagicMock

import numpy as np
import pytest
from sqlalchemy.orm import Session

from app.models import Conversation, Project
from app.services.forage import (
    CorpusData,
    _add_context_to_result,
    _add_context_window_to_result,
    _create_base_result,
    _enrich_result,
    _get_target_num_results,
    _load_faiss_index,
    _process_search_results,
    _should_include_result,
    get_corpora_stats,
)
from app.utils.common import CORPUS_RESOURCE_TYPE


def _make_corpus(name: str = "test_corpus") -> MagicMock:
    """
    Return a minimal mock Corpus object.

    Args:
        name: The name of the corpus

    Returns:
        A minimal mock Corpus object
    """
    corpus = MagicMock()
    corpus.name = name
    corpus.context_window = None
    return corpus


def _make_docs(*speakers_contents: tuple[str, str]) -> dict:
    """
    Build a data["docs"] dict from (speaker, content) pairs.

    Args:
        speakers_contents: A tuple of (speaker, content) pairs

    Returns:
        A dictionary of document data
    """
    return {
        i: {"speaker_name": sp, "content": ct, "conversation_id": 1}
        for i, (sp, ct) in enumerate(speakers_contents)
    }


class TestGetTargetNumResults:
    """
    Test the _get_target_num_results function, which translates
    the input_scope and date_range to a result limit.
    """

    def test_top_10(self) -> None:
        """The top_10 scope returns 10 results."""
        assert _get_target_num_results("top_10") == 10

    def test_top_100(self) -> None:
        """The top_100 scope returns 100 results."""
        assert _get_target_num_results("top_100") == 100

    def test_top_50(self) -> None:
        """The top_50 scope returns 50 results."""
        assert _get_target_num_results("top_50") == 50

    def test_unknown_scope_defaults_to_100(self) -> None:
        """Unknown scopes default to 100 results."""
        assert _get_target_num_results("with_bio") == 100

    def test_date_range_returns_large_number(self) -> None:
        """
        Returns a large sentinel when date range provided so the
        caller can fetch all vectors and filter by date in Python.
        """
        result = _get_target_num_results(
            "top_100", date_range=["2024-01-01", "2024-12-31"]
        )
        assert result == 10_000_000

    def test_date_range_overrides_top_n_scope(self) -> None:
        """Date range takes precedence so all results are fetched for filtering."""
        result = _get_target_num_results(
            "top_10", date_range=["2024-01-01", "2024-06-01"]
        )
        assert result == 10_000_000


class TestShouldIncludeResult:
    """
    Test the _should_include_result function, which checks if a result should
    be included based on the date range and whether to restrict to highlights.
    """

    def _data(self, conv_id: int, start_time: str) -> CorpusData:
        """
        Build a data dict from a conversation ID and start time.

        Args:
            conv_id: The conversation ID
            start_time: The start time of the conversation

        Returns:
            A CorpusData object with the conversation data
        """
        return cast(
            CorpusData, {"conversations": {conv_id: {"start_time": start_time}}}
        )

    def test_no_date_range_always_included(self) -> None:
        """No date range should always include results."""
        assert (
            _should_include_result(
                cast(CorpusData, cast(Any, {})), None, False, {"conversation_id": 1}
            )
            is True
        )

    def test_result_within_range(self) -> None:
        """Should include if within range."""
        data = self._data(1, "2024-06-15T10:00:00")
        assert (
            _should_include_result(
                data, ["2024-01-01", "2024-12-31"], False, {"conversation_id": 1}
            )
            is True
        )

    def test_result_before_range(self) -> None:
        """Shouldn't include if before range."""
        data = self._data(1, "2023-12-31T23:59:59")
        assert (
            _should_include_result(
                data, ["2024-01-01", "2024-12-31"], False, {"conversation_id": 1}
            )
            is False
        )

    def test_result_after_range(self) -> None:
        """Shouldn't include if after range."""
        data = self._data(1, "2025-01-01T00:00:00")
        assert (
            _should_include_result(
                data, ["2024-01-01", "2024-12-31"], False, {"conversation_id": 1}
            )
            is False
        )

    def test_result_on_start_boundary_included(self) -> None:
        """Should include if at start of range."""
        data = self._data(1, "2024-01-01T00:00:00")
        assert (
            _should_include_result(
                data, ["2024-01-01", "2024-12-31"], False, {"conversation_id": 1}
            )
            is True
        )

    def test_result_on_end_boundary_included(self) -> None:
        """Should include if at end of range."""
        data = self._data(1, "2024-12-31T23:59:59")
        assert (
            _should_include_result(
                data, ["2024-01-01", "2024-12-31"], False, {"conversation_id": 1}
            )
            is True
        )

    def test_unknown_conversation_excluded(self) -> None:
        """Results whose conversation is not in data are excluded."""
        data = cast(CorpusData, {"conversations": {}})
        assert (
            _should_include_result(
                data, ["2024-01-01", "2024-12-31"], False, {"conversation_id": 999}
            )
            is False
        )


class TestCreateBaseResult:
    """
    Test the _should_include_result function,
    which builds a dictionary from FAISS output.
    """

    def test_speaker_and_corpus_name(self) -> None:
        """Base result should include correty name and type."""
        corpus = _make_corpus("my_corpus")
        data = cast(CorpusData, {"docs": _make_docs(("Alice", "hello"))})
        result = _create_base_result(corpus, data, 0.25, 0, 0, 0)
        assert result["speaker_name"] == "Alice"
        assert result[CORPUS_RESOURCE_TYPE] == "my_corpus"

    def test_res_idx_is_one_based(self) -> None:
        """res_idx = start_index + i + 1 so display is 1-based."""
        corpus = _make_corpus()
        data = cast(CorpusData, {"docs": _make_docs(("Alice", "hello"))})
        result = _create_base_result(corpus, data, 0.1, 0, 0, 0)
        assert result["res_idx"] == 1

    def test_res_idx_offset_by_start_index(self) -> None:
        """Make sure index start offset works properly."""
        corpus = _make_corpus()
        data = cast(CorpusData, {"docs": _make_docs(("Alice", "hello"))})
        result = _create_base_result(corpus, data, 0.1, 0, 0, 10)
        assert result["res_idx"] == 11

    def test_distance_stored_as_python_float(self) -> None:
        """numpy float32 values must be converted to plain float."""
        corpus = _make_corpus()
        data = cast(CorpusData, {"docs": _make_docs(("Alice", "hello"))})
        result = _create_base_result(
            corpus, data, cast(float, np.float32(0.75)), 0, 0, 0
        )
        assert isinstance(result["distance"], float)
        assert abs(result["distance"] - 0.75) < 1e-4


class TestAddContextToResult:
    """
    Test the _add_context_to_result function, which
    attaches previous/next speaker turn context.
    """

    def _make_data(self) -> CorpusData:
        """
        Build a CorpusData dict of docs.

        Returns:
            A CorpusData object with the conversation data
        """
        return cast(
            CorpusData,
            {
                "docs": _make_docs(
                    ("Prev", "Previous text"),
                    ("Target", "Target text"),
                    ("Next", "Next text"),
                )
            },
        )

    def test_attaches_prev_and_next_speaker(self) -> None:
        """Context should add previous and next speakers."""
        data = self._make_data()
        result: dict = {}
        _add_context_to_result(data, result, 1)
        assert result["prev_speaker_name"] == "Prev"
        assert result["prev_content"] == "Previous text"
        assert result["next_speaker_name"] == "Next"
        assert result["next_content"] == "Next text"


class TestAddContextWindowToResult:
    """
    Test the _add_context_window_to_result function, which
    builds a sliding context window for the corpus.
    """

    def _make_data(self, n: int = 5) -> CorpusData:
        """
        Build a CorpusData dict of docs.

        Args:
            n: the number of docs to create (defaults to 5)

        Returns:
            A CorpusData object with the conversation data
        """
        return cast(
            CorpusData, {"docs": {i: {"content": f"Sentence {i}"} for i in range(n)}}
        )

    def test_highlights_match_sentence(self) -> None:
        """Context should include the given sentence."""
        data = self._make_data()
        result: dict = {}
        _add_context_window_to_result(1, data, result, 2)
        assert "**Sentence 2**" in result["content"]

    def test_includes_surrounding_context(self) -> None:
        """Context should include previous/next sentences."""
        data = self._make_data()
        result: dict = {}
        _add_context_window_to_result(1, data, result, 2)
        assert "Sentence 1" in result["content"]
        assert "Sentence 3" in result["content"]

    def test_handles_start_of_corpus_gracefully(self) -> None:
        """Negative indices produce KeyErrors that are silently suppressed."""
        data = self._make_data()
        result: dict = {}
        _add_context_window_to_result(2, data, result, 0)
        assert "**Sentence 0**" in result["content"]

    def test_handles_end_of_corpus_gracefully(self) -> None:
        """Indices past the end produce KeyErrors that are silently suppressed."""
        data = self._make_data(3)
        result: dict = {}
        _add_context_window_to_result(2, data, result, 2)
        assert "**Sentence 2**" in result["content"]


class TestGetCorpusDateRange:
    """
    Test the get_corpus_date_range function, which scans conversation dates.
    """

    def _add_conv(
        self,
        db_session: Session,
        project: Project,
        start_time: datetime | None,
        last_updated: datetime,
    ) -> None:
        """
        Create a conversation object.

        Args:
            db_session (Session): the database session
            project (Project): the project the conversation is in
            start_time (datetime | None): the start time of the conversation
            last_updated (datetime): the last updated time of the conversation
        """
        conv = Conversation(
            title="Test",
            recording_platform="zoom",
            last_updated=last_updated,
            start_time=start_time,
            projects=[project],
        )
        db_session.add(conv)
        db_session.flush()

    def test_single_conversation(self, db_session: Session, project: Project) -> None:
        """
        Bounds for one conversation should be the conversation date.

        Args:
            db_session (Session): the database session
            project (Project): the project the conversation is in
        """
        dt = datetime(2024, 6, 15)
        self._add_conv(db_session, project, start_time=dt, last_updated=dt)
        result = get_corpora_stats([project.id])[project.id]
        assert result["earliestConversation"] == "2024-06-15"
        assert result["latestConversation"] == "2024-06-15"

    def test_multiple_conversations_picks_bounds(
        self, db_session: Session, project: Project
    ) -> None:
        """
        Bounds should be earliest and latest conversation dates.

        Args:
            db_session (Session): the database session
            project (Project): the project the conversation is in
        """
        for dt in [datetime(2024, 1, 1), datetime(2024, 6, 15), datetime(2023, 12, 1)]:
            self._add_conv(db_session, project, start_time=dt, last_updated=dt)
        result = get_corpora_stats([project.id])[project.id]
        assert result["earliestConversation"] == "2023-12-01"
        assert result["latestConversation"] == "2024-06-15"

    def test_falls_back_to_last_updated_when_no_start_time(
        self, db_session: Session, project: Project
    ) -> None:
        """
        If no start date shoudl default to last updated.

        Args:
            db_session (Session): the database session
            project (Project): the project the conversation is in
        """
        dt = datetime(2024, 3, 20)
        self._add_conv(db_session, project, start_time=None, last_updated=dt)
        result = get_corpora_stats([project.id])[project.id]
        assert result["earliestConversation"] == "2024-03-20"
        assert result["latestConversation"] == "2024-03-20"

    def test_empty_conversations_returns_na(self, project: Project) -> None:
        """
        If no conversation, should return "N/A".

        Args:
            project (Project): the project the conversation is in
        """
        result = get_corpora_stats([project.id])[project.id]
        assert result["earliestConversation"] == "N/A"
        assert result["latestConversation"] == "N/A"


class TestLoadFaissIndex:
    """
    Test the _load_faiss_index function.
    """

    def test_raises_when_faiss_index_is_none(self) -> None:
        """ValueError is raised immediately when the project has no stored index."""
        project = MagicMock()
        project.faiss_index = None
        with pytest.raises(ValueError, match="No FAISS index"):
            _load_faiss_index(project)


class TestEnrichResult:
    """
    Test the _enrich_result function, which branches
    on with_bio, with_context, and context_window.
    """

    def _make_data(self) -> CorpusData:
        """
        Build a CorpusData dict of docs.

        Returns:
            A CorpusData object with the conversation data
        """
        return cast(
            CorpusData,
            {
                "docs": _make_docs(
                    ("Prev", "Previous text"),
                    ("Alice", "Target text"),
                    ("Next", "Next text"),
                ),
                "speaker_intros": {
                    (10, "Alice"): ["Alice intro line 1", "Alice intro line 2"]
                },
            },
        )

    def _make_corpus(self, context_window: int | None = None) -> MagicMock:
        """
        Create a corpus object with the given context window.

        Args:
            context_window (int | None, optional): the context window

        Returns:
            MagicMock: the corpus object
        """
        corpus = MagicMock()
        corpus.context_window = context_window
        return corpus

    def test_with_bio_adds_speaker_intro(self) -> None:
        """'with_bio' in input_scope populates result['speaker_intro']."""
        data = self._make_data()
        corpus = self._make_corpus()
        result: dict[str, Any] = {
            "res_idx": 2,
            "conversation_id": 10,
            "speaker_name": "Alice",
        }
        _enrich_result(corpus, data, "top_100_with_bio", result)
        assert "speaker_intro" in result
        assert "Alice intro line 1" in result["speaker_intro"]

    def test_with_bio_missing_speaker_gives_empty_string(self) -> None:
        """Speaker not in speaker_intros yields an empty string, not an error."""
        data = self._make_data()
        corpus = self._make_corpus()
        result = {"res_idx": 2, "conversation_id": 10, "speaker_name": "Unknown"}
        _enrich_result(corpus, data, "top_100_with_bio", result)
        assert result["speaker_intro"] == ""

    def test_with_context_adds_prev_next(self) -> None:
        """'with_context' in input_scope calls _add_context_to_result."""
        data = self._make_data()
        corpus = self._make_corpus()
        result = {"res_idx": 2, "conversation_id": 10, "speaker_name": "Alice"}
        _enrich_result(corpus, data, "top_100_with_context", result)
        assert result["prev_speaker_name"] == "Prev"
        assert result["next_speaker_name"] == "Next"

    def test_context_window_builds_window(self) -> None:
        """corpus.context_window triggers _add_context_window_to_result."""
        data = self._make_data()
        corpus = self._make_corpus(context_window=1)
        result: dict[str, Any] = {
            "res_idx": 2,
            "conversation_id": 10,
            "speaker_name": "Alice",
        }
        _enrich_result(corpus, data, "top_100", result)
        assert "**Target text**" in result["content"]

    def test_no_special_scope_leaves_result_unchanged(self) -> None:
        """Plain 'top_100' scope does not add bio, context, or window."""
        data = self._make_data()
        corpus = self._make_corpus()
        result = {"res_idx": 2, "conversation_id": 10, "speaker_name": "Alice"}
        _enrich_result(corpus, data, "top_100", result)
        assert "speaker_intro" not in result
        assert "prev_speaker_name" not in result
        assert "content" not in result


class TestProcessSearchResults:
    """
    Test the _process_search_results function, which runs the full pipeline,
    including skiping negatives, filtering by start/end dates, and capping results.
    """

    def _make_data(self) -> CorpusData:
        """
        Build a CorpusData dict of docs.

        Returns:
            A CorpusData object with the conversation data
        """
        return cast(
            CorpusData,
            {
                "docs": {
                    0: {
                        "speaker_name": "Alice",
                        "content": "hello",
                        "conversation_id": 1,
                    },
                    1: {
                        "speaker_name": "Bob",
                        "content": "world",
                        "conversation_id": 1,
                    },
                    2: {
                        "speaker_name": "Carol",
                        "content": "foo",
                        "conversation_id": 1,
                    },
                },
                "conversations": {1: {"start_time": "2024-06-01T00:00:00"}},
                "speaker_intros": {},
            },
        )

    def _search_results(self, indices: list[int], distances: list[float]) -> tuple:
        """
        Create mock search results for testing.

        Args:
            indices (list[int]): the indices of the 'results'
            distances (list[float]): the FAISS distances of the 'results'

        Returns:
            tuple: the search results
        """
        return (
            np.array([distances], dtype="float32"),
            np.array([indices]),
        )

    def test_returns_results_for_valid_indices(self) -> None:
        """Valid indices should have valid results."""
        corpus = _make_corpus()
        data = self._make_data()
        search_res = self._search_results([0, 1], [0.1, 0.2])
        results = _process_search_results(
            corpus, data, None, "top_100", False, search_res, 0
        )
        assert len(results) == 2

    def test_skips_negative_indices(self) -> None:
        """FAISS pads unfilled slots with -1; these must be skipped."""
        corpus = _make_corpus()
        data = self._make_data()
        search_res = self._search_results([-1, 0, -1], [0.0, 0.1, 0.0])
        results = _process_search_results(
            corpus, data, None, "top_100", False, search_res, 0
        )
        assert len(results) == 1
        assert results[0]["speaker_name"] == "Alice"

    def test_date_range_filters_out_of_range(self) -> None:
        """No results if no convos in date range."""
        corpus = _make_corpus()
        data = self._make_data()
        # All conversations are 2024-06-01; use a range that excludes them
        search_res = self._search_results([0, 1, 2], [0.1, 0.2, 0.3])
        results = _process_search_results(
            corpus, data, ["2025-01-01", "2025-12-31"], "top_100", False, search_res, 0
        )
        assert len(results) == 0

    def test_date_range_includes_matching(self) -> None:
        """Should be results if within dates."""
        corpus = _make_corpus()
        data = self._make_data()
        search_res = self._search_results([0, 1], [0.1, 0.2])
        results = _process_search_results(
            corpus, data, ["2024-01-01", "2024-12-31"], "top_100", False, search_res, 0
        )
        assert len(results) == 2

    def test_result_cap_from_input_scope(self) -> None:
        """top_1 should stop after collecting one result."""
        corpus = _make_corpus()
        data = self._make_data()
        search_res = self._search_results([0, 1, 2], [0.1, 0.2, 0.3])
        results = _process_search_results(
            corpus, data, None, "top_1", False, search_res, 0
        )
        assert len(results) == 1

    def test_start_index_offsets_res_idx(self) -> None:
        """start_index shifts res_idx so multi-corpus merging stays consistent."""
        corpus = _make_corpus()
        data = self._make_data()
        search_res = self._search_results([0], [0.1])
        results = _process_search_results(
            corpus, data, None, "top_100", False, search_res, 5
        )
        assert results[0]["res_idx"] == 6  # start_index(5) + i(0) + 1
