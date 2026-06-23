"""Tests the Organization model."""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Organization, Tool
from tests.constants import TEST_DESCRIPTION, TEST_NAME


@pytest.mark.parametrize("use_tool", [False, True])
def test_organization_create(db_session: Session, tool: Tool, use_tool: bool) -> None:
    """Test creating organization."""
    test_organization = Organization(
        name=TEST_NAME, description=TEST_DESCRIPTION, tools=[tool] if use_tool else []
    )
    db_session.add(test_organization)
    db_session.commit()

    found_organization = db_session.execute(
        select(Organization).where(Organization.name == TEST_NAME)
    ).scalar_one()
    assert found_organization is not None

    # Check fields
    assert found_organization.name == TEST_NAME
    assert found_organization.description == TEST_DESCRIPTION

    # Check relationships
    assert len(found_organization.tools) == (1 if use_tool else 0)
    assert found_organization.tools == ([tool] if use_tool else [])
    if use_tool:
        assert found_organization.tools[0].id == tool.id


def test_invalid_organization_create(db_session: Session) -> None:
    """Test creating organization with invalid data (should fail)."""
    with pytest.raises(IntegrityError):
        test_organization = Organization(name=None)
        db_session.add(test_organization)
        db_session.commit()


def test_organization_update(db_session: Session) -> None:
    """Test updating organization."""
    test_organization = Organization(name=TEST_NAME, description=TEST_DESCRIPTION)
    db_session.add(test_organization)
    db_session.commit()

    # Update organization name
    updated_name = f"{TEST_NAME}_updated"
    test_organization.name = updated_name
    db_session.commit()

    # Verify update
    updated_organization = db_session.get(Organization, test_organization.id)
    assert updated_organization is not None
    assert updated_organization.name == updated_name


def test_organization_delete(db_session: Session) -> None:
    """Test deleting organization."""
    test_organization = Organization(name=TEST_NAME, description=TEST_DESCRIPTION)
    db_session.add(test_organization)
    db_session.commit()

    # Delete organization
    db_session.delete(test_organization)
    db_session.commit()

    # Verify deletion
    assert db_session.get(Organization, test_organization.id) is None


def test_not_cascading_organization_delete(db_session: Session, tool: Tool) -> None:
    """Verify deleting organization does not delete tool."""
    test_organization = Organization(
        name=TEST_NAME, description=TEST_DESCRIPTION, tools=[tool]
    )
    db_session.add(test_organization)
    db_session.commit()

    # Delete organization
    db_session.delete(test_organization)
    db_session.commit()

    # Should not delete tool
    assert db_session.get(Tool, tool.id) is not None


def test_organization_name_uniqueness_constraint(db_session: Session) -> None:
    """Verify organization name uniqueness constraint."""
    test_organization = Organization(
        name=TEST_NAME,
        description=TEST_DESCRIPTION,
    )
    db_session.add(test_organization)
    db_session.commit()

    with pytest.raises(IntegrityError):
        # Create organization with same name (should fail)
        db_session.add(Organization(name=TEST_NAME, description=TEST_DESCRIPTION))
        db_session.commit()


def test_organization_repr(db_session: Session, tool: Tool) -> None:
    """Verify organization string representation."""
    test_organization = Organization(
        name=TEST_NAME, description=TEST_DESCRIPTION, tools=[tool]
    )
    db_session.add(test_organization)
    db_session.commit()

    tool_names = ", ".join([f"'{tool.name}'" for tool in test_organization.tools])
    expected_repr = (
        f"<Organization(id={test_organization.id},name='{test_organization.name}',"
        f"""tools=[{tool_names}])>"""
    )
    assert repr(test_organization) == expected_repr
