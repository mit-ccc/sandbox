"""Forage utilities."""

import json
from collections.abc import Callable, Generator
from functools import lru_cache
from typing import Any

import numpy as np
from flask import current_app
from sentence_transformers import SentenceTransformer

from app.configurations.forage import PUBLIC_CORTICO_CONVERSATION_IDS
from app.utils.common import CORPUS_RESOURCE_TYPE, get_aws_secret

CORPORA: dict[str, Any] = {}
EMBEDDING_MODEL = "all-MiniLM-L6-v2"


def _format_conversation_date(conv_info: dict[str, Any]) -> str:
    """
    Format the conversation date, preferring start_time over last_updated.

    Args:
        conv_info: The conversation information

    Returns:
        The date string
    """
    for key in ("start_time", "last_updated"):
        value = conv_info.get(key)
        if value:
            if isinstance(value, str):
                return value
            if hasattr(value, "strftime"):
                return str(value.strftime("%Y-%m-%d"))
    return ""


def _log_result_error(error: Exception, result_idx: str) -> None:
    """
    Log result processing errors consistently.

    Args:
        error: The error to log
        result_idx: The index of the result
    """
    current_app.logger.error(f"Error formatting result {result_idx}: {str(error)}")


def chunks(items: list[Any], n: int) -> Generator[list[Any], None, None]:
    """
    Chunk a list of items into smaller lists.

    Args:
        items: The items to chunk
        n: The size of the chunks

    Returns:
        The chunks
    """
    buf = []
    for item in items:
        buf.append(item)
        if len(buf) == n:
            yield buf
            buf = []
    if buf:
        yield buf


def format_results(
    corpus_data: dict[str, Any] | None, results: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """
    Format the results for the frontend.

    Args:
        corpus_data: The corpus data
        results: The results to format

    Returns:
        The formatted results


    corpus_data = {
        "faiss_index": faiss_index,
        "conversations": conversations,
        "docs": docs,
        "speaker_intros": speaker_intros,
    }

    results = speaker turns

    """
    formatted_results = []
    for result in results:
        formatted_result: dict[str, Any] = {
            "res_idx": result.get("res_idx"),
            "speaker_name": result.get("speaker_name"),
            "content": result.get("content"),
            "conversation_id": result.get("conversation_id"),
            "audio_start_offset": result.get("audio_start_offset"),
            "distance": result.get("distance"),
            CORPUS_RESOURCE_TYPE: result.get(CORPUS_RESOURCE_TYPE),
            "conversation_title": "Unknown",
            "start_time": "Unknown Date",
            "playback_link": playback_link(
                result.get("conversation_id", ""),
                result.get("audio_start_offset", 0.0),
            ),
            "highlights": result.get("highlights"),
        }

        if corpus_data and "conversations" in corpus_data:
            try:
                conv_id = result["conversation_id"]
                conv_info = corpus_data["conversations"].get(conv_id, {})
                if (
                    "conversation_metadata" in conv_info
                    and conv_info.get("conversation_metadata", None) is not None
                ):
                    conv_metadata = json.loads(conv_info["conversation_metadata"])
                else:
                    conv_metadata = {}
                if "youtube_video_id" in conv_metadata:
                    pb_link = youtube_link(
                        conv_metadata["youtube_video_id"],
                        result.get("audio_start_offset", 0.0),
                    )
                else:
                    pb_link = playback_link(
                        conv_id,
                        result.get("audio_start_offset", 0.0),
                    )
                formatted_result.update(
                    {
                        "conversation_title": conv_info.get("title", "Unknown"),
                        "start_time": _format_conversation_date(conv_info),
                        "playback_link": pb_link,
                    }
                )
            except Exception as e:
                _log_result_error(e, result.get("res_idx", "unknown"))
        formatted_results.append(formatted_result)
    return formatted_results


@lru_cache(maxsize=32)
def get_encoder() -> Callable[[list[str]], np.ndarray]:
    """
    Get the encoder for the embedding model.

    Returns:
        The encoder
    """
    model = SentenceTransformer(EMBEDDING_MODEL, device="cpu")
    return model.encode


def get_help_text(res: dict[str, str]) -> str | None:
    """
    Get the help text for a result.

    Args:
        res: The result to get the help text for

    Returns:
        The help text
    """
    if "speaker_intro" in res and res["speaker_intro"]:
        return res["speaker_intro"]

    if "prev_speaker_name" in res and res["prev_speaker_name"]:
        s = f"Previous speaker: {res['prev_speaker_name']}\n"
        s += f"Previous speaker turn: {res['prev_content']}\n"
        s += f"Next speaker: {res['next_speaker_name']}\n"
        s += f"Next speaker turn: {res['next_content']}\n"
        return s

    return None


def get_openai_api_key() -> str:
    """
    Get the OpenAI API key.

    Returns:
        The OpenAI API key
    """
    secret_name = current_app.config["OPENAI_API_KEY_SECRET_NAME"]
    if not secret_name:
        raise ValueError("OPENAI_API_KEY_SECRET_NAME is not configured")
    secret = get_aws_secret(secret_name)
    return str(secret[secret_name])


def get_public_conversation_ids() -> list[int]:
    """Get the public Fora collection IDs, provided by Hope."""
    return PUBLIC_CORTICO_CONVERSATION_IDS


def playback_link(conv_id: str | int, start_time: float) -> str:
    """
    Get the playback link for a conversation.

    Args:
        conv_id: The conversation ID
        start_time: The start time

    Returns:
        The playback link
    """
    return f"https://app.cortico.ai/conversation/{conv_id}?t={start_time}"


def youtube_link(youtube_video_id: str, start_time: float) -> str:
    """
    Format a deep-link into to a Youtube video.
    """
    return f"https://www.youtube.com/watch?v={youtube_video_id}&t={start_time}"
