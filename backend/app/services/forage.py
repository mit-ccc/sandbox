"""Forage service."""

import contextlib
from functools import lru_cache
from typing import Any, TypedDict

import faiss
import numpy as np
from flask import current_app

from app.configurations.forage import ForageConfig
from app.dbutils.conversations import get_speaker_turns_by_project
from app.dbutils.projects import get_project_by_id
from app.models import Conversation, Project, db
from app.models.association_tables import project_conversation
from app.utils.common import CORPUS_RESOURCE_TYPE
from app.utils.forage import get_encoder

CORPUS_CACHE_VERSION_KEY = "forage:cache:version:{corpus_id}"


class CorpusData(TypedDict):
    """Typed dictionary for corpus data."""

    faiss_index: faiss.Index
    conversations: dict[int, dict[str, Any]]  # cortico_id → conversation.to_dict()
    docs: dict[int, dict[str, Any]]  # index_in_corpus → speaker turn doc
    speaker_intros: dict[tuple[int, str], list[str]]


def _get_cache_version(corpus_id: int) -> int:
    key = CORPUS_CACHE_VERSION_KEY.format(corpus_id=corpus_id)
    val = current_app.redis.get(key)
    return int(val) if val else 0


def bump_cache_version(corpus_id: int) -> None:
    """Increment the cache version for a corpus, invalidating all workers' caches."""
    key = CORPUS_CACHE_VERSION_KEY.format(corpus_id=corpus_id)
    current_app.redis.incr(key)


def _add_context_to_result(
    data: CorpusData, result: dict[str, Any], result_index: int
) -> None:
    """
    Add previous and next speaker context to result.

    Args:
        data: The full data for the corpus
        result: The result to add the context to
        result_index: The index of the result
    """
    result["prev_speaker_name"] = data["docs"][result_index - 1]["speaker_name"]
    result["prev_content"] = data["docs"][result_index - 1]["content"]
    result["next_speaker_name"] = data["docs"][result_index + 1]["speaker_name"]
    result["next_content"] = data["docs"][result_index + 1]["content"]


def _add_context_window_to_result(
    context_window: int, data: CorpusData, result: dict[str, Any], result_index: int
) -> None:
    """
    Add context window around the result.

    Args:
        context_window: The number of sentences to add before and after the result
        data: The full data for the corpus
        result: The result to add the context to
        result_index: The index of the result
    """
    match_sentence = data["docs"][result_index]["content"]
    result["content"] = ""

    # Add previous context
    for j in range(result_index - context_window, result_index):
        with contextlib.suppress(KeyError):
            result["content"] += " " + data["docs"][j]["content"]

    # Add highlighted match
    result["content"] += " **" + match_sentence + "**"

    # Add following context
    for j in range(result_index + 1, result_index + context_window + 1):
        with contextlib.suppress(KeyError):
            result["content"] += " " + data["docs"][j]["content"]


def _create_base_result(
    corpus: Project,
    data: CorpusData,
    distance: float,
    i: int,
    result_index: int,
    start_index: int,
) -> dict[str, Any]:
    """
    Create a base result dictionary from search data.

    Args:
        corpus: The corpus the result is from
        data: The full data for the corpus
        distance: The distance of the result
        i: The count to add to the start index
        result_index: The index of the result
        start_index: The index to start the query at

    Returns:
        The base result dictionary
    """
    res = dict(data["docs"][result_index])
    res["res_idx"] = start_index + i + 1
    res["distance"] = float(distance)
    res[CORPUS_RESOURCE_TYPE] = corpus.name
    return res


def _enrich_result(
    corpus: Project, data: CorpusData, input_scope: str, result: dict[str, Any]
) -> None:
    """
    Enrich result with additional data based on input scope.

    Args:
        corpus: The corpus the result is from
        data: The full data for the corpus
        input_scope: The input scope for the query
        result: The result to enrich
    """
    res_idx = result["res_idx"] - 1  # Adjust for 1-based indexing

    # Get speaker intro as bio if requested
    if "with_bio" in input_scope:
        result["speaker_intro"] = " ".join(
            data["speaker_intros"].get(
                (int(result["conversation_id"]), result["speaker_name"]), []
            )
        )

    # Get context if requested
    if "with_context" in input_scope:
        _add_context_to_result(data, result, res_idx)

    # Get context window for corpus
    if corpus.context_window:
        _add_context_window_to_result(corpus.context_window, data, result, res_idx)


def _get_query_embedding(user_input: str) -> np.ndarray:
    """
    Get embedding for user query.

    Args:
        user_input: The user input query

    Returns:
        The embedding for the user query
    """
    try:
        encode = get_encoder()
        embedding = encode([user_input])
        if embedding is None:
            raise ValueError("Failed to generate embedding for query")
        return embedding
    except Exception as e:
        current_app.logger.error(f"Error generating embedding for query: {e}")
        raise


def _get_target_num_results(
    input_scope: str, date_range: list[str] | None = None
) -> int:
    """Get the target number of results to return.

    When a date_range is provided, returns a large sentinel so the caller can
    fetch all vectors and filter by date in Python.  The actual result cap is
    always derived from input_scope (pass date_range=None to get that cap).

    Args:
        input_scope: The input scope for the query
        date_range: The date range to query

    Returns:
        The target number of results to return
    """
    if date_range is not None:
        return 10_000_000  # fetch all vectors so date filtering works
    if input_scope.startswith("top_"):
        return int(input_scope.split("_")[1])
    return 100


def _load_faiss_index(project: Project) -> faiss.Index:
    """Load the FAISS index for a project.

    Args:
        project: The project to load the FAISS index for

    Returns:
        The FAISS index for the project
    """
    if project.faiss_index is None:
        raise ValueError("No FAISS index found for this project.")
    buffer = np.frombuffer(project.faiss_index, dtype="uint8")
    return faiss.deserialize_index(buffer)


def _process_search_results(
    corpus: Project,
    data: CorpusData,
    date_range: list[str] | None,
    input_scope: str,
    restrict_to_highlights: bool,
    search_results: tuple[np.ndarray, np.ndarray],
    start_index: int,
) -> list[dict[str, Any]]:
    """
    Process and enrich search results.

    Args:
        corpus: The corpus to process the search results for
        data: The data for the corpus
        date_range: The date range to query
        input_scope: The input scope for the query
        restrict_to_highlights: Whether to limit to highlighted results
        search_results: The search results
        start_index: The index to start the query at

    Returns:
        The processed search results
    """
    distances, items = search_results
    results = []
    target_num_results = _get_target_num_results(input_scope)

    for i, res_idx in enumerate(items[0]):
        if res_idx < 0:
            continue

        res_idx = int(res_idx)
        result = _create_base_result(
            corpus, data, distances[0][i], i, res_idx, start_index
        )

        if _should_include_result(data, date_range, restrict_to_highlights, result):
            _enrich_result(corpus, data, input_scope, result)
            results.append(result)

        if len(results) >= target_num_results:
            break

    return results


def _search_faiss_index(
    embedding: np.ndarray,
    faiss_index: Any,
    input_scope: str,
    date_range: list[str] | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Search the FAISS index with the query embedding.

    Args:
        embedding: The embedding to search the FAISS index with
        faiss_index: The FAISS index to search
        input_scope: The input scope for the query
        date_range: Optional date range to query

    Returns:
        The distances and indices of the search results
    """
    faiss_index.nprobe = ForageConfig.FAISS_NPROBE
    # When date filtering, fetch all vectors so Python can filter by date,
    # but still respect the index size. Otherwise, fetch only what we need.
    fetch_k = (
        faiss_index.ntotal
        if date_range is not None
        else _get_target_num_results(input_scope)
    )
    num_results = min(fetch_k, faiss_index.ntotal)
    if num_results == 0:
        return np.array([[]]), np.array([[]])
    query_vec = np.zeros((1, embedding.shape[1])).astype("float32")
    query_vec[0] = embedding
    distances, indices = faiss_index.search(query_vec, num_results)
    return distances, indices


def _should_include_result(
    data: CorpusData,
    date_range: list[str] | None,
    restrict_to_highlights: bool,
    result: dict[str, Any],
) -> bool:
    """
    Check if result should be included based on date range and whether
    to restrict to highlights.

    Args:
        data: The data for the corpus
        date_range: The date range to query
        restrict_to_highlights: Whether to restrict to highlighted results
        result: The result to check

    Returns:
        True if the result should be included, False otherwise
    """
    if restrict_to_highlights:
        highlights = result.get("highlights") or []
        if not highlights:
            return False

    if date_range is None:
        return True

    conv_id = result["conversation_id"]
    conversation = data.get("conversations", {}).get(conv_id, {})
    conversation_date = conversation.get("start_time", "")[:10]  # YYYY-MM-DD

    return bool(
        conversation_date
        and conversation_date >= date_range[0]
        and conversation_date <= date_range[1]
    )


def get_corpora_stats(project_ids: list[int]) -> dict[int, dict[str, Any]]:
    """
    Get conversation count and date range for each project in a single query.

    Args:
        project_ids: List of project IDs to query

    Returns:
        Dictionary mapping project_id to a dictionary with the following keys:
        - conversationCount: The number of conversations in the project
        - earliestConversation: The earliest conversation date in the project
        - latestConversation: The latest conversation date in the project
    """
    if not project_ids:
        return {}

    effective_date = db.func.coalesce(
        Conversation.start_time,
        Conversation.last_updated,
    )
    rows = db.session.execute(
        db.select(
            project_conversation.c.project_id,
            db.func.count(Conversation.id).label("count"),
            db.func.min(effective_date).label("earliest"),
            db.func.max(effective_date).label("latest"),
        )
        .join(Conversation, Conversation.id == project_conversation.c.conversation_id)
        .where(project_conversation.c.project_id.in_(project_ids))
        .group_by(project_conversation.c.project_id)
    ).all()

    result = {
        pid: {
            "conversationCount": 0,
            "earliestConversation": "N/A",
            "latestConversation": "N/A",
        }
        for pid in project_ids
    }
    for row in rows:
        result[row.project_id] = {
            "conversationCount": row.count,
            "earliestConversation": row.earliest.strftime("%Y-%m-%d")
            if row.earliest
            else "N/A",  # noqa: E501
            "latestConversation": row.latest.strftime("%Y-%m-%d")
            if row.latest
            else "N/A",  # noqa: E501
        }
    return result


def load_data(corpus: Project) -> CorpusData | None:
    """
    Load Forage data for given corpus.

    Args:
        corpus: The Project (corpus) to load data for

    Returns:
        The loaded data or None if loading fails.
    """
    return _load_data_by_id(corpus.id, _get_cache_version(corpus.id))


@lru_cache(maxsize=32)
def _load_data_by_id(corpus_id: int, _version: int) -> CorpusData | None:
    """
    Load Forage data for given corpus ID.

    Args:
        corpus_id: The ID of the corpus to load data for
        _version: The version of the data

    Returns:
        The loaded data or None if loading fails.
    """
    corpus = get_project_by_id(corpus_id)
    if not corpus:
        return None
    docs = {}
    conversations = {}
    speaker_intros: dict[tuple[int, str], list[str]] = {}
    conversation_id_lookup = {}
    for conversation in corpus.conversations:
        if conversation.cortico_id is None:
            continue
        conversation_id_lookup[conversation.id] = conversation.cortico_id
        conversations[conversation.cortico_id] = conversation.to_dict()

    speaker_turns = get_speaker_turns_by_project(corpus)
    for turn in speaker_turns:
        doc = turn.to_dict()
        doc["content"] = " ".join(turn.words)

        # Ensure convo_cortico_id is an int (use default -1 if None)
        convo_cortico_id = conversation_id_lookup.get(turn.conversation_id, -1)
        doc["conversation_id"] = convo_cortico_id

        # Add timestamp information for playback links
        if turn.word_timestamps and len(turn.word_timestamps) > 0:
            start_time_seconds = turn.word_timestamps[0][0]
            doc["audio_start_offset"] = start_time_seconds
        else:
            doc["audio_start_offset"] = 0.0

        if turn.index_in_corpus is None:
            continue
        docs[turn.index_in_corpus] = doc

        # Keep track of first turn for each speaker
        speaker_name = turn.speaker_name
        content = " ".join(turn.words)
        intro_content = speaker_intros.get((convo_cortico_id, speaker_name), [])
        if len(intro_content) < ForageConfig.MAX_SPEAKER_INTRO_TURNS:
            intro_content.append(content)
            speaker_intros[(convo_cortico_id, speaker_name)] = intro_content

    # Get FAISS index
    faiss_index = _load_faiss_index(corpus)
    data: CorpusData = {
        "faiss_index": faiss_index,
        "conversations": conversations,
        "docs": docs,
        "speaker_intros": speaker_intros,
    }

    return data


def run_query(
    corpus: Project,
    data: CorpusData,
    user_input: str,
    input_scope: str,
    start_index: int = 0,
    date_range: list[str] | None = None,
    restrict_to_highlights: bool = False,
    embedding: np.ndarray | None = None,
) -> list[dict[str, Any]]:
    """
    Run a query on the data for a corpus. Retrieves related snippets using FAISS index.

    Args:
        user_input: The user input query
        data: The data for the corpus
        input_scope: The input scope for the query
        corpus: The corpus to run the query on
        start_index: The index to start the query at
        date_range: The date range to query
        embedding: Pre-computed query embedding computed from user_input if not provided

    Returns:
        The results of the query
    """
    if embedding is None:
        embedding = _get_query_embedding(user_input)
    search_results = _search_faiss_index(
        embedding,
        data["faiss_index"],
        input_scope,
        date_range,
    )
    processed_results = _process_search_results(
        corpus,
        data,
        date_range,
        input_scope,
        restrict_to_highlights,
        search_results,
        start_index,
    )
    return processed_results
