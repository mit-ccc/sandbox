"""GPT API utilities for Forage analysis."""

import logging
import random
import re
from collections import defaultdict
from typing import Any

from openai import OpenAI

from app.utils.common import replace_commas
from app.utils.forage import get_openai_api_key
from app.utils.rate_limiter import BaseRateLimiter

# Default model
DEFAULT_MODEL = "gpt-5.2"

logger = logging.getLogger(__name__)

_client: OpenAI | None = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(api_key=get_openai_api_key())
    return _client


def _format_examples(input_scope: str, results: list[dict[str, Any]]) -> list[str]:
    """
    Format results into examples based on input scope.

    Args:
        input_scope: The input scope
        results: The results to format

    Returns:
        The formatted examples
    """
    if "with_bio" in input_scope:
        return [
            f'- [{r["res_idx"]}] "{r["content"]}" (from {r["speaker_name"]}, '
            f'whose first remarks were: "{r["speaker_intro"]}")'
            for r in results
        ]
    elif "with_context" in input_scope:
        return [
            f'- [{r["res_idx"]}] {r["prev_speaker_name"]}: "{r["prev_content"]}"\n'
            f'{r["speaker_name"]}: "{r["content"]}"\n'
            f'{r["next_speaker_name"]}: "{r["next_content"]}"'
            for r in results
        ]
    else:
        return [f'- [{r["res_idx"]}] "{r["content"]}"' for r in results]


def _adjust_prompt(prompt: str, max_words: int = 20000) -> str:
    """
    Adjust the prompt if it exceeds max_words by removing
    randomly selected lines until it doesn't. Do not delete the
    first or the last few lines to avoid deleting instructional text.

    Args:
        prompt: The prompt to adjust
        max_words: The maximum number of words the prompt can have

    Returns:
        The adjusted prompt
    """
    attempts = 0
    while len(prompt.split()) > max_words and attempts < 1000:
        prompt_lines = prompt.split("\n")
        prompt_lines = [x[:200] for x in prompt_lines]
        if len(prompt_lines) < 3:
            break
        remove_line = random.randint(1, len(prompt_lines) - 3)
        if not prompt_lines[remove_line].endswith(":"):
            del prompt_lines[remove_line]
            prompt = "\n".join(prompt_lines)
        attempts += 1
    return prompt


def analyze_citations(
    md: str, results: list[dict[str, Any]]
) -> tuple[str, dict[int, int]]:
    """
    Replace comment IDs in the summary with links to the relevant highlights.

    Args:
        md: The markdown to analyze
        results: The results to analyze

    Returns:
        The analyzed markdown and citation counts
    """
    citation_counts: dict[int, int] = defaultdict(int)  # result_idx -> count

    # In parenthesized lists of citations, remove commas and parens
    md = re.sub(r"\(\[[^\]]+\](, \[[^\]]+\])*\)", replace_commas, md)

    for res in results:
        res_idx = res["res_idx"]
        speaker_name = res.get("speaker_name", "Unknown")

        # Simple citation patterns like original Forage
        citation_patterns = [
            f"[{res_idx}]",
            f"[{res_idx},",
            f" {res_idx},",
            f" {res_idx}]",
        ]

        for pattern in citation_patterns:
            if pattern in md:
                citation_counts[res_idx] += md.count(pattern)

                # Simple citation format like original Forage
                replacement_text = (
                    f" <sup>[{speaker_name} (#{res_idx})](#cite-{res_idx})</sup> "
                )
                md = md.replace(pattern, replacement_text)

    return md, dict(citation_counts)


def run_gpt_query(
    prompt: str,
    model: str = DEFAULT_MODEL,
    rate_limiter: BaseRateLimiter | None = None,
) -> tuple[str, tuple[int, int]]:
    """
    Run a GPT query with the given prompt.

    Args:
        prompt: The prompt to run the query with
        model: The model to use
        rate_limiter: Optional rate limiter to throttle API calls

    Returns:
        Tuple of (response text, (prompt_tokens, completion_tokens))
    """
    if rate_limiter is not None:
        rate_limiter.acquire()

    try:
        # Use max_completion_tokens for new models
        response = _get_client().chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            max_completion_tokens=2000,
        )
        result = response.choices[0].message.content or ""
        usage = response.usage
        tokens = (usage.prompt_tokens, usage.completion_tokens) if usage else (0, 0)
        return result, tokens

    except Exception as e:
        logger.error(f"GPT query failed: {str(e)}")
        raise


def run_rag_query(
    input_scope: str,
    model: str,
    results: list[dict[str, Any]],
    user_input: str,
    rate_limiter: BaseRateLimiter | None = None,
) -> tuple[str, tuple[int, int]]:
    """
    Run a RAG query using GPT to analyze the results.

    Args:
        input_scope: The input scope
        model: The model to use
        results: The results to analyze
        user_input: The user input
        rate_limiter: Optional rate limiter to throttle API calls

    Returns:
        Tuple of (analysis text, (prompt_tokens, completion_tokens))
    """
    examples = _format_examples(input_scope, results)
    example_str = "\n".join(examples)

    prompt = (
        "Below are remarks from conversations, with an ID shown in brackets:\n\n"
        "###\n\n"
        f"{example_str}\n\n"
        "###\n\n"
        f"Please format response as Markdown with proper headings. Please be sure to cite by ID in brackets. Answer the following: "  # noqa: E501
        f"{user_input}\n\n"
    )
    prompt = _adjust_prompt(prompt)
    return run_gpt_query(prompt=prompt, model=model, rate_limiter=rate_limiter)
