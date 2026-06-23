"""Tests the Board model."""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Board, Excerpt, Project
from app.models.enums import Visibility
from tests.constants import TEST_TITLE, TEST_VISIBILITY


def test_board_create(db_session: Session, excerpt: Excerpt, project: Project) -> None:
    """Test creating board."""
    test_board = Board(
        title=TEST_TITLE,
        visibility=TEST_VISIBILITY,
        excerpts=[excerpt],
        project=project,
    )
    db_session.add(test_board)
    db_session.commit()

    found_board = db_session.execute(
        select(Board).where(Board.title == TEST_TITLE)
    ).scalar_one_or_none()
    assert found_board is not None

    # Check fields
    assert found_board.title == TEST_TITLE
    assert found_board.visibility == Visibility(TEST_VISIBILITY)
    assert found_board.description is None

    # Check project relationship
    assert found_board.project_id == project.id

    # Check excerpt relationship
    assert len(found_board.excerpts) == 1
    assert found_board.excerpts[0].id == excerpt.id
    board_excerpt_query = (
        select(Excerpt.id)
        .select_from(Excerpt)
        .join(Board.excerpts.property.secondary)
        .join(Board)
        .where(Board.id == found_board.id)
    )
    board_excerpt_result = db_session.execute(board_excerpt_query).scalar_one_or_none()
    assert board_excerpt_result is not None
    assert board_excerpt_result == excerpt.id


@pytest.mark.parametrize(
    "use_project, title, visibility",
    [
        (True, None, TEST_VISIBILITY),
        (True, TEST_TITLE, None),
        # (True, TEST_TITLE, "wrong_visibility"),
        (False, TEST_TITLE, TEST_VISIBILITY),
    ],
)
def test_invalid_board_create(
    db_session: Session,
    project: Project,
    excerpt: Excerpt,
    use_project: bool,
    title: str | None,
    visibility: str | None,
) -> None:
    """Test creating board with invalid fields (should fail)."""
    test_project = project if use_project else None

    with pytest.raises(IntegrityError):
        test_board = Board(
            title=title,
            visibility=visibility,
            project=test_project,
            excerpts=[excerpt],
        )
        db_session.add(test_board)
        db_session.commit()


def test_board_update(db_session: Session, project: Project, excerpt: Excerpt) -> None:
    """Test updating board."""
    test_board = Board(
        title=TEST_TITLE,
        visibility=TEST_VISIBILITY,
        project=project,
        excerpts=[excerpt],
    )
    db_session.add(test_board)
    db_session.commit()

    # Update board title
    updated_title = f"{TEST_TITLE}_updated"
    test_board.title = updated_title
    db_session.commit()

    # Verify update
    updated_board = db_session.get(Board, test_board.id)
    assert updated_board is not None
    assert updated_board.title == updated_title


def test_board_delete(db_session: Session, project: Project, excerpt: Excerpt) -> None:
    """Test deleting board."""
    test_board = Board(
        title=TEST_TITLE,
        visibility=TEST_VISIBILITY,
        project=project,
        excerpts=[excerpt],
    )
    db_session.add(test_board)
    db_session.commit()

    # Delete board
    db_session.delete(test_board)
    db_session.commit()

    # Verify deletion
    assert db_session.get(Board, test_board.id) is None


def test_not_cascading_board_delete(
    db_session: Session, project: Project, excerpt: Excerpt
) -> None:
    """
    Verify deleting a board does not delete associated excerpts or projects.
    """
    test_board = Board(
        title=TEST_TITLE,
        visibility=TEST_VISIBILITY,
        project=project,
        excerpts=[excerpt],
    )
    db_session.add(test_board)
    db_session.commit()

    # Delete board
    db_session.delete(test_board)
    db_session.commit()

    # Should not delete excerpts or projects
    assert db_session.get(Excerpt, excerpt.id) is not None
    assert db_session.get(Project, project.id) is not None


def test_board_repr(db_session: Session, project: Project, excerpt: Excerpt) -> None:
    """Test board string representation."""
    test_board = Board(
        title=TEST_TITLE,
        visibility=TEST_VISIBILITY,
        project=project,
        excerpts=[excerpt],
    )
    db_session.add(test_board)
    db_session.commit()

    expected_repr = (
        f"<Board(id={test_board.id},title='{test_board.title}',excerpts="
        f"{test_board.excerpts})>"
    )
    assert repr(test_board) == expected_repr
