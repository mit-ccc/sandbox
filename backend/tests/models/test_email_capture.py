"""Tests the EmailCapture model."""

from datetime import datetime

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, StatementError
from sqlalchemy.orm import Session

from app.models import EmailCapture, Tool
from tests.constants import TEST_EMAIL, TEST_NAME, TEST_TOOL_STATUS


@pytest.fixture(scope="function")
def additional_tool(db_session: Session) -> Tool:
    """Create a test tool."""
    tool = Tool(name=f"Additional {TEST_NAME}", status=TEST_TOOL_STATUS)
    db_session.add(tool)
    db_session.flush()
    return tool


@pytest.mark.parametrize("use_additional_tool", [False, True])
def test_email_capture_create(
    db_session: Session,
    tool: Tool,
    additional_tool: Tool,
    use_additional_tool: bool,
) -> None:
    """Test creating email capture."""
    created_at = datetime.now()
    updated_at = created_at
    test_email_capture = EmailCapture(
        email=TEST_EMAIL,
        created_at=created_at,
        updated_at=updated_at,
        entry_tool_id=tool.id,
    )
    db_session.add(test_email_capture)

    if use_additional_tool:
        db_session.flush()
        test_email_capture.additional_tools.append(additional_tool)
        db_session.add(test_email_capture)

    db_session.commit()

    found_email_capture = db_session.execute(
        select(EmailCapture).where(EmailCapture.email == TEST_EMAIL)
    ).scalar_one()
    assert found_email_capture is not None

    # Check fields
    assert found_email_capture.email == TEST_EMAIL
    assert found_email_capture.created_at == created_at
    assert found_email_capture.updated_at == updated_at

    # Check entry tool relationship
    assert found_email_capture.entry_tool_id == tool.id

    # Check additional tools relationship
    assert len(found_email_capture.additional_tools) == (
        1 if use_additional_tool else 0
    )
    assert found_email_capture.additional_tools == (
        [additional_tool] if use_additional_tool else []
    )
    if use_additional_tool:
        assert found_email_capture.additional_tools[0].id == additional_tool.id
        email_capture_additional_tool_query = (
            select(Tool.id)
            .select_from(Tool)
            .join(EmailCapture.additional_tools.property.secondary)
            .join(EmailCapture)
            .where(EmailCapture.id == found_email_capture.id)
        )
        email_capture_additional_tool_result = db_session.execute(
            email_capture_additional_tool_query
        ).scalar_one_or_none()
        assert email_capture_additional_tool_result is not None
        assert email_capture_additional_tool_result == additional_tool.id


@pytest.mark.parametrize(
    "email, entry_tool_id",
    [
        (None, 1),
        # ("test@examp", 1),
        (TEST_EMAIL, None),
        # (TEST_EMAIL, -1),
        # (TEST_EMAIL, str(1)),
    ],
)
def test_invalid_email_capture_create(
    db_session: Session,
    email: str | None,
    entry_tool_id: int | None,
) -> None:
    """Test creating email capture with invalid fields (should fail)."""
    with pytest.raises((IntegrityError, StatementError)):
        test_email_capture = EmailCapture(
            email=email,
            created_at=datetime.now(),
            updated_at=datetime.now(),
            entry_tool_id=entry_tool_id,
        )
        db_session.add(test_email_capture)
        db_session.commit()


def test_email_capture_update(
    db_session: Session, tool: Tool, additional_tool: Tool
) -> None:
    """Test updating email capture."""
    test_email_capture = EmailCapture(email=TEST_EMAIL, entry_tool_id=tool.id)
    db_session.add(test_email_capture)
    db_session.commit()

    # Update email capture entry tool ID
    test_email_capture.entry_tool_id = additional_tool.id
    db_session.commit()

    # Verify update
    updated_email_capture = db_session.get(EmailCapture, test_email_capture.id)
    assert updated_email_capture is not None
    assert updated_email_capture.entry_tool_id == additional_tool.id


def test_email_capture_delete(db_session: Session, tool: Tool) -> None:
    """Test deleting email capture."""
    test_email_capture = EmailCapture(email=TEST_EMAIL, entry_tool_id=tool.id)
    db_session.add(test_email_capture)
    db_session.commit()

    # Delete email capture
    db_session.delete(test_email_capture)
    db_session.commit()

    # Verify deletion
    assert db_session.get(EmailCapture, test_email_capture.id) is None


def test_email_capture_delete_relationships(
    db_session: Session, tool: Tool, additional_tool: Tool
) -> None:
    """Test deleting email capture relationships."""
    test_email_capture = EmailCapture(email=TEST_EMAIL, entry_tool_id=tool.id)
    db_session.add(test_email_capture)
    db_session.flush()

    test_email_capture.additional_tools.append(additional_tool)
    db_session.commit()

    # Delete email capture
    db_session.delete(test_email_capture)
    db_session.commit()

    # Verify deletion
    assert db_session.get(EmailCapture, test_email_capture.id) is None

    # Should not delete entry tool or additional tool
    assert db_session.get(Tool, tool.id) is not None
    assert db_session.get(Tool, additional_tool.id) is not None


def test_email_uniqueness_constraint(db_session: Session, tool: Tool) -> None:
    """Test email uniqueness constraint."""
    test_email_capture = EmailCapture(email=TEST_EMAIL, entry_tool_id=tool.id)
    db_session.add(test_email_capture)
    db_session.flush()

    with pytest.raises(IntegrityError):
        db_session.add(EmailCapture(email=TEST_EMAIL, entry_tool_id=tool.id))
        db_session.commit()


def test_email_capture_repr(
    db_session: Session, tool: Tool, additional_tool: Tool
) -> None:
    """Test email capture string representation."""
    test_email_capture = EmailCapture(email=TEST_EMAIL, entry_tool_id=tool.id)
    db_session.add(test_email_capture)
    db_session.flush()
    test_email_capture.additional_tools.append(additional_tool)
    db_session.commit()

    expected_repr = (
        f"<EmailCapture(id={test_email_capture.id},email='{test_email_capture.email}'"
        f",entry_tool='{test_email_capture.entry_tool.name}',additional_tools=["
        f"'{additional_tool.name}'])>"
    )
    assert repr(test_email_capture) == expected_repr
