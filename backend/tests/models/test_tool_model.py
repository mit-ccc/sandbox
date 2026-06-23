"""Tests the Tool model."""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Tool
from tests.constants import TEST_NAME, TEST_TOOL_STATUS


def test_tool_create(db_session: Session) -> None:
    """Test creating tool."""
    test_tool = Tool(name=TEST_NAME, status=TEST_TOOL_STATUS)
    db_session.add(test_tool)
    db_session.commit()

    found_tool = db_session.execute(
        select(Tool).where(Tool.name == TEST_NAME)
    ).scalar_one_or_none()
    assert found_tool is not None

    # Check fields
    assert found_tool.name == TEST_NAME
    assert found_tool.status == TEST_TOOL_STATUS


@pytest.mark.parametrize(
    "name, status",
    [(None, TEST_TOOL_STATUS), (TEST_NAME, None)],
)
def test_invalid_tool_create(db_session: Session, name: str, status: str) -> None:
    """Test creating tool with invalid fields (should fail)."""
    with pytest.raises(IntegrityError):
        test_tool = Tool(name=name, status=status)
        db_session.add(test_tool)
        db_session.commit()


def test_tool_update(db_session: Session) -> None:
    """Test updating tool."""
    # Create tool
    test_tool = Tool(name=TEST_NAME, status=TEST_TOOL_STATUS)
    db_session.add(test_tool)
    db_session.commit()

    # Update tool name
    updated_name = f"{TEST_NAME}_updated"
    test_tool.name = updated_name
    db_session.commit()

    # Verify updated tool name
    updated_tool = db_session.get(Tool, test_tool.id)
    assert updated_tool is not None
    assert updated_tool.name == updated_name


def test_tool_delete(db_session: Session) -> None:
    """Test deleting tool."""
    # Create tool
    test_tool = Tool(name=TEST_NAME, status=TEST_TOOL_STATUS)
    db_session.add(test_tool)
    db_session.commit()

    # Delete tool
    db_session.delete(test_tool)
    db_session.commit()

    # Verify tool is deleted
    assert db_session.get(Tool, test_tool.id) is None


def test_tool_name_uniqueness_constraint(db_session: Session) -> None:
    """Test tool name uniqueness constraint."""
    test_tool = Tool(name=TEST_NAME, status=TEST_TOOL_STATUS)
    db_session.add(test_tool)
    db_session.commit()

    with pytest.raises(IntegrityError):
        test_tool = Tool(name=TEST_NAME, status=TEST_TOOL_STATUS)
        db_session.add(test_tool)
        db_session.commit()


def test_tool_repr(db_session: Session) -> None:
    """Test tool string representation."""
    test_tool = Tool(name=TEST_NAME, status=TEST_TOOL_STATUS)
    db_session.add(test_tool)
    db_session.commit()

    expected_repr = (
        f"<Tool(id={test_tool.id},name='{TEST_NAME}',status='{TEST_TOOL_STATUS}')>"
    )
    assert repr(test_tool) == expected_repr
