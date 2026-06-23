"""Tests for the ForageQuery model."""

from datetime import datetime

from sqlalchemy.orm import Session

from app.models import Account, Organization, Project
from app.models.forage_query import ForageQuery

TEST_QUERY = "test search query"
TEST_OBJECTIVE = "generate_themes"
TEST_DATE_RANGE = ["2024-01-01", "2024-12-31"]
TEST_INPUT_SCOPE = "top_100"
TEST_MODEL = "gpt-4o"
TEST_TASK_ID = "test-task-id-123"
TEST_ANALYSIS_RESULTS = "## Themes\n- Theme 1\n- Theme 2"


def test_create_with_query_only(db_session: Session) -> None:
    """ForageQuery can be created with only the required 'query' field."""
    fq = ForageQuery(query=TEST_QUERY)
    db_session.add(fq)
    db_session.commit()

    found = db_session.get(ForageQuery, fq.id)
    assert found is not None
    assert found.query == TEST_QUERY


def test_optional_fields_default_to_null(db_session: Session) -> None:
    """All optional fields are None when not explicitly provided."""
    fq = ForageQuery(query=TEST_QUERY)
    db_session.add(fq)
    db_session.commit()

    found = db_session.get(ForageQuery, fq.id)
    assert found is not None
    assert found.objective is None
    assert found.date_range is None
    assert found.input_scope is None
    assert found.result_count is None
    assert found.search_duration_ms is None
    assert found.search_task_id is None
    assert found.search_results is None
    assert found.model is None
    assert found.prompt_tokens is None
    assert found.completion_tokens is None
    assert found.analysis_duration_ms is None
    assert found.analysis_task_id is None
    assert found.analysis_results is None
    assert found.error is None
    assert found.user is None


def test_created_at_auto_populated(db_session: Session) -> None:
    """created_at is set automatically on insert and is a recent timestamp."""
    before = datetime.now()
    fq = ForageQuery(query=TEST_QUERY)
    db_session.add(fq)
    db_session.commit()
    after = datetime.now()

    assert before <= fq.created_at <= after


def test_create_with_all_fields(
    db_session: Session, account: Account, project: Project
) -> None:
    """ForageQuery persists all fields correctly when fully populated."""
    fq = ForageQuery(
        query=TEST_QUERY,
        objective=TEST_OBJECTIVE,
        date_range=TEST_DATE_RANGE,
        input_scope=TEST_INPUT_SCOPE,
        result_count=10,
        search_duration_ms=250,
        search_task_id=TEST_TASK_ID,
        search_results=[{"res_idx": 1, "content": "sample text"}],
        model=TEST_MODEL,
        prompt_tokens=500,
        completion_tokens=200,
        analysis_duration_ms=1000,
        analysis_task_id=TEST_TASK_ID,
        analysis_results=TEST_ANALYSIS_RESULTS,
        user=account,
        corpora=[project],
    )
    db_session.add(fq)
    db_session.commit()

    found = db_session.get(ForageQuery, fq.id)
    assert found is not None
    assert found.objective == TEST_OBJECTIVE
    assert found.date_range == TEST_DATE_RANGE
    assert found.input_scope == TEST_INPUT_SCOPE
    assert found.result_count == 10
    assert found.search_duration_ms == 250
    assert found.model == TEST_MODEL
    assert found.prompt_tokens == 500
    assert found.completion_tokens == 200
    assert found.analysis_results == TEST_ANALYSIS_RESULTS


def test_update_analysis_fields(db_session: Session) -> None:
    """Analysis fields can be written after the initial search-only record."""
    fq = ForageQuery(query=TEST_QUERY, search_task_id=TEST_TASK_ID, result_count=5)
    db_session.add(fq)
    db_session.commit()

    fq.model = TEST_MODEL
    fq.analysis_results = TEST_ANALYSIS_RESULTS
    fq.prompt_tokens = 300
    fq.completion_tokens = 100
    db_session.commit()

    found = db_session.get(ForageQuery, fq.id)
    assert found is not None
    assert found.model == TEST_MODEL
    assert found.analysis_results == TEST_ANALYSIS_RESULTS
    assert found.prompt_tokens == 300
    assert found.completion_tokens == 100


def test_record_error(db_session: Session) -> None:
    """The error field can be set after a failed search."""
    fq = ForageQuery(query=TEST_QUERY)
    db_session.add(fq)
    db_session.commit()

    fq.error = "Search timed out"
    db_session.commit()

    found = db_session.get(ForageQuery, fq.id)
    assert found is not None
    assert found.error == "Search timed out"


def test_delete(db_session: Session) -> None:
    """ForageQuery can be deleted."""
    fq = ForageQuery(query=TEST_QUERY)
    db_session.add(fq)
    db_session.commit()

    fq_id = fq.id
    db_session.delete(fq)
    db_session.commit()

    assert db_session.get(ForageQuery, fq_id) is None


def test_delete_does_not_cascade_to_account(
    db_session: Session, account: Account
) -> None:
    """Deleting a ForageQuery does not delete the linked Account."""
    fq = ForageQuery(query=TEST_QUERY, user=account)
    db_session.add(fq)
    db_session.commit()

    db_session.delete(fq)
    db_session.commit()

    assert db_session.get(Account, account.id) is not None


def test_delete_does_not_cascade_to_project(
    db_session: Session, project: Project
) -> None:
    """Deleting a ForageQuery does not delete the linked Project."""
    fq = ForageQuery(query=TEST_QUERY, corpora=[project])
    db_session.add(fq)
    db_session.commit()

    db_session.delete(fq)
    db_session.commit()

    assert db_session.get(Project, project.id) is not None


def test_user_relationship(db_session: Session, account: Account) -> None:
    """ForageQuery correctly links to its owning Account."""
    fq = ForageQuery(query=TEST_QUERY, user=account)
    db_session.add(fq)
    db_session.commit()

    found = db_session.get(ForageQuery, fq.id)
    assert found is not None
    assert found.user_id == account.id
    assert found.user is not None
    assert found.user.email == account.email


def test_corpora_relationship(db_session: Session, project: Project) -> None:
    """ForageQuery can be linked to a corpus Project."""
    fq = ForageQuery(query=TEST_QUERY, corpora=[project])
    db_session.add(fq)
    db_session.commit()

    found = db_session.get(ForageQuery, fq.id)
    assert found is not None
    assert len(found.corpora) == 1
    assert found.corpora[0].id == project.id


def test_multiple_corpora(
    db_session: Session, organization: Organization, account: Account
) -> None:
    """ForageQuery supports many-to-many relationship with Project (corpora)."""
    project_a = Project(name="Corpus A", organization=organization, accounts=[account])
    project_b = Project(name="Corpus B", organization=organization, accounts=[account])
    db_session.add_all([project_a, project_b])
    db_session.flush()

    fq = ForageQuery(query=TEST_QUERY, corpora=[project_a, project_b], user=account)
    db_session.add(fq)
    db_session.commit()

    found = db_session.get(ForageQuery, fq.id)
    assert found is not None
    assert len(found.corpora) == 2
