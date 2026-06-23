"""Celery tasks for running Forage searches."""

import time
from typing import Any

import requests
from flask import current_app
from openai import (
    APIConnectionError,
    APITimeoutError,
    InternalServerError,
    RateLimitError,
)
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from app.celery import celery_app
from app.configurations.forage import ForageConfig
from app.dbutils.accounts import get_user_by_id
from app.dbutils.projects import (
    get_project_by_name,
    get_project_by_resource_type_and_name,
)
from app.models import ForageQuery, db
from app.services.forage import (
    _get_query_embedding,
    _get_target_num_results,
    load_data,
    run_query,
)
from app.services.forage_processing_tasks import process_corpus
from app.utils.common import CORPUS_RESOURCE_TYPE
from app.utils.forage import format_results
from app.utils.gpt import analyze_citations, run_rag_query

_OPENAI_TRANSIENT_ERRORS = (
    APIConnectionError,
    APITimeoutError,
    InternalServerError,
    RateLimitError,
    OperationalError,
)


@celery_app.task(  # type: ignore[untyped-decorator]
    autoretry_for=_OPENAI_TRANSIENT_ERRORS,
    max_retries=3,
    queue="interactive",  # High-priority queue
    retry_backoff=True,
    soft_time_limit=540,  # 9 minutes soft limit
    time_limit=600,  # 10 minutes hard limit
)
def run_forage_analysis(
    input_scope: str,
    log_id: int,
    model: str,
    results: list[dict[str, Any]],
    user_input: str,
) -> dict[str, Any]:
    """
    Run forage analysis with GPT as a background task.

    Args:
        input_scope: Scope of results to analyze
        log_id: ForageQuery row ID to update with analysis results
        model: AI model to use
        results: Search results to analyze
        user_input: The analysis prompt/query

    Returns:
        Dictionary with 'analysis' and 'rerankedResults' keys
    """
    t0 = time.monotonic()
    analysis_error = None
    try:
        rate_limiter = getattr(current_app, "openai_rate_limiter", None)
        analysis, (prompt_tokens, completion_tokens) = run_rag_query(
            input_scope=input_scope,
            model=model,
            results=results,
            user_input=user_input,
            rate_limiter=rate_limiter,
        )
    except Exception as e:
        analysis_error = str(e)
        try:
            log = db.session.get(ForageQuery, log_id)
            if log:
                log.error = analysis_error
                db.session.commit()
        except Exception:
            db.session.rollback()
        raise

    duration_ms = int((time.monotonic() - t0) * 1000)
    analysis_markdown, citation_counts = analyze_citations(md=analysis, results=results)

    # Rerank results by citation count
    reranked_results = sorted(
        results,
        key=lambda x: citation_counts.get(x.get("res_idx", 0), 0),
        reverse=True,
    )

    try:
        log = db.session.get(ForageQuery, log_id)
        if log:
            log.model = model
            log.prompt_tokens = prompt_tokens
            log.completion_tokens = completion_tokens
            log.analysis_duration_ms = duration_ms
            log.analysis_task_id = run_forage_analysis.request.id or ""
            log.search_results = reranked_results
            log.analysis_results = analysis_markdown
            db.session.commit()
        else:
            current_app.logger.error(
                f"ForageQuery {log_id} not found, analysis not logged."
            )
    except Exception as e:
        current_app.logger.error(
            f"Failed to update ForageQuery {log_id} (analysis): {e}"
        )
        db.session.rollback()

    return {
        "analysis": analysis_markdown,
        "rerankedResults": reranked_results,
    }


@celery_app.task(  # type: ignore[untyped-decorator]
    autoretry_for=(requests.ConnectionError, requests.Timeout, SQLAlchemyError),
    max_retries=3,
    queue="interactive",  # High-priority queue
    retry_backoff=True,
    soft_time_limit=540,  # 9 minutes soft limit
    time_limit=600,  # 10 minutes hard limit
)
def run_forage_search(
    corpora: list[str],
    input_scope: str,
    subject: str,
    authenticated_user_id: int | None = None,
    date_range: list[str] | None = None,
    restrict_to_highlights: bool = False,
    objective: str | None = None,
) -> dict[str, Any]:
    """
    Run forage search as a background task.

    Args:
        corpora: List of corpus names/IDs to search
        input_scope: Scope setting for results
        subject: Search query string
        authenticated_user_id: User ID for permission checking
        date_range: Date range filter
        objective: Selected analysis objective key

    Returns:
        Dictionary with 'results' and 'logId' keys
    """
    t0 = time.monotonic()
    authenticated_user = (
        get_user_by_id(authenticated_user_id) if authenticated_user_id else None
    )

    results = []
    start_index = 0
    all_conversations: dict = {}  # merged across corpora for format_results
    corpus_objs = []
    search_errors = []

    # Compute embedding once — reused across all corpora
    try:
        embedding = _get_query_embedding(subject)
    except Exception as e:
        return {
            "results": [],
            "logId": None,
            "searchErrors": [f"Failed to compute embedding: {e}"],
        }

    for corpus in corpora:
        if corpus == "public":
            corpus = ForageConfig.PUBLIC_CORPUS_NAME

        try:
            corpus_obj = get_project_by_resource_type_and_name(
                cortico_resource_type=CORPUS_RESOURCE_TYPE, project_name=corpus
            )
            # Look by name alone if we fail to find a cortico corpus resource
            if not corpus_obj:
                corpus_obj = get_project_by_name(project_name=corpus)
        except Exception:
            msg = f"Error getting corpus: {corpus}"
            current_app.logger.error(msg)
            search_errors.append(msg)
            continue

        if not corpus_obj:
            continue

        # Check access permissions.
        # As it stands, we allow every user access to the public corpus
        is_public_corpus = corpus_obj.name == ForageConfig.PUBLIC_CORPUS_NAME

        if not is_public_corpus and (
            not authenticated_user or corpus_obj not in authenticated_user.projects
        ):
            continue

        corpus_objs.append(corpus_obj)

        try:
            corpus_data = load_data(corpus_obj)
            if corpus_data is None:
                continue

            all_conversations.update(corpus_data.get("conversations", {}))
            corpus_result = run_query(
                corpus=corpus_obj,
                data=corpus_data,
                date_range=date_range,
                restrict_to_highlights=restrict_to_highlights,
                input_scope=input_scope,
                start_index=start_index,
                user_input=subject,
                embedding=embedding,
            )
            results.extend(corpus_result)
            start_index = len(results)
        except KeyError as e:
            msg = (
                f"Corpus {corpus}: FAISS index out of sync "
                f"(missing doc index {e}). Reprocessing to fix."
            )
            current_app.logger.error(msg)
            search_errors.append(msg)
            process_corpus.delay(corpus_obj.id)
            continue
        except Exception as e:
            msg = f"Error processing corpus {corpus}: {str(e)}"
            current_app.logger.error(msg)
            search_errors.append(msg)
            continue

    # Sort and trim to the configured limit across all corpora
    if len(corpora) > 1:
        results.sort(key=lambda x: x.get("distance", 0))
    results = results[: _get_target_num_results(input_scope)]

    # Format results using merged conversation data from all searched corpora
    if results:
        try:
            formatted_results = format_results(
                {"conversations": all_conversations},
                results,
            )
        except Exception:
            current_app.logger.warning(
                "format_results failed, returning raw", exc_info=True
            )
            formatted_results = results
    else:
        formatted_results = []

    log_id = None
    try:
        log = ForageQuery(
            query=subject,
            objective=objective,
            corpora=corpus_objs,
            date_range=date_range,
            input_scope=input_scope,
            result_count=len(formatted_results),
            search_results=formatted_results,
            search_duration_ms=int((time.monotonic() - t0) * 1000),
            search_task_id=run_forage_search.request.id or "",
            user_id=authenticated_user_id,
            error="\n".join(search_errors) if search_errors else None,
        )
        db.session.add(log)
        db.session.commit()
        log_id = log.id
    except Exception as e:
        current_app.logger.error(f"Failed to log ForageQuery (search): {e}")
        db.session.rollback()

    return {
        "results": formatted_results,
        "logId": log_id,
        "searchErrors": search_errors,
    }
