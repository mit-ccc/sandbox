"""Tests the Project model."""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Account, Conversation, Organization, Project
from tests.constants import TEST_CORTICO_ID, TEST_DESCRIPTION, TEST_NAME, TEST_RESOURCE


@pytest.mark.parametrize("parent_project", [False, True])
def test_project_create(
    db_session: Session,
    account: Account,
    conversation: Conversation,
    organization: Organization,
    project: Project,
    parent_project: bool,
) -> None:
    """Test creating project"""
    test_project = Project(
        name=TEST_NAME,
        description=TEST_DESCRIPTION,
        cortico_id=TEST_CORTICO_ID,
        cortico_resource_type=TEST_RESOURCE,
        organization=organization,
        conversations=[conversation],
        accounts=[account],
        parent_project=project if parent_project else None,
    )
    db_session.add(test_project)
    db_session.commit()

    found_project = db_session.execute(
        select(Project).where(Project.name == TEST_NAME)
    ).scalar_one_or_none()
    assert found_project is not None

    # Check fields
    assert found_project.name == TEST_NAME
    assert found_project.description == TEST_DESCRIPTION
    assert found_project.cortico_id == TEST_CORTICO_ID
    assert found_project.cortico_resource_type == TEST_RESOURCE

    # Check organization relationship
    assert found_project.organization_id == organization.id

    # Check conversation relationship
    assert len(found_project.conversations) == 1
    assert found_project.conversations == [conversation]
    assert found_project.conversations[0].id == conversation.id
    project_conversation_query = (
        select(Conversation.id)
        .select_from(Conversation)
        .join(Project.conversations.property.secondary)
        .join(Project)
        .where(Project.id == found_project.id)
    )
    project_conversation_result = db_session.execute(
        project_conversation_query
    ).scalar_one_or_none()
    assert project_conversation_result is not None
    assert project_conversation_result == conversation.id

    # Check account relationship
    assert len(found_project.accounts) == 1
    assert found_project.accounts[0].id == account.id
    project_account_query = (
        select(Account.id)
        .select_from(Account)
        .join(Project.accounts.property.secondary)
        .join(Project)
        .where(Project.id == found_project.id)
    )
    project_account_result = db_session.execute(
        project_account_query
    ).scalar_one_or_none()
    assert project_account_result is not None
    assert project_account_result == account.id

    # Check parent project relationship
    assert found_project.parent_project_id == (project.id if parent_project else None)
    if parent_project:
        assert found_project.parent_project is not None
        assert found_project.parent_project.id == project.id
    else:
        assert found_project.parent_project is None


@pytest.mark.parametrize(
    "name, use_organization, use_account",
    [
        # ("",  True, True),
        (None, False, True),
        (TEST_NAME, True, False),
    ],
)
def test_invalid_project_create(
    db_session: Session,
    account: Account,
    organization: Organization,
    name: str,
    use_organization: bool,
    use_account: bool,
) -> None:
    """Test creating project with invalid fields (should fail)."""
    test_organization = organization if use_organization else None
    test_accounts = [account] if use_account else []

    with pytest.raises((IntegrityError, ValueError)):
        test_project = Project(
            name=name,
            organization=test_organization,
            accounts=test_accounts,
        )
        db_session.add(test_project)
        db_session.commit()


def test_project_update(
    db_session: Session, account: Account, organization: Organization
) -> None:
    """Test updating project"""
    test_project = Project(
        name=TEST_NAME, organization=organization, accounts=[account]
    )
    db_session.add(test_project)
    db_session.commit()

    # Update project name
    updated_name = f"{TEST_NAME}_updated"
    test_project.name = updated_name
    db_session.commit()

    # Check updated project name
    updated_project = db_session.get(Project, test_project.id)
    assert updated_project is not None
    assert updated_project.name == updated_name


def test_project_delete(
    db_session: Session, account: Account, organization: Organization
) -> None:
    """Test deleting project"""
    test_project = Project(
        name=TEST_NAME, organization=organization, accounts=[account]
    )
    db_session.add(test_project)
    db_session.commit()

    # Delete project
    db_session.delete(test_project)
    db_session.commit()

    # Check project is deleted
    assert db_session.get(Project, test_project.id) is None


def test_not_cascading_project_delete(
    db_session: Session, account: Account, organization: Organization, project: Project
) -> None:
    """
    Verify deleting project does delete associated parent project, organization,
    or account.
    """
    test_project = Project(
        name=TEST_NAME,
        organization=organization,
        accounts=[account],
        parent_project=project,
    )
    db_session.add(test_project)
    db_session.commit()

    db_session.delete(test_project)
    db_session.commit()

    # Should not delete parent project, organization, or account
    assert db_session.get(Project, project.id) is not None
    assert db_session.get(Organization, organization.id) is not None
    assert db_session.get(Account, account.id) is not None


def test_project_accounts_validation(
    db_session: Session, organization: Organization
) -> None:
    """Make sure project has at least one account."""
    with pytest.raises(ValueError):
        test_project = Project(
            name=TEST_NAME,
            organization=organization,
            accounts=[],
        )
        db_session.add(test_project)
        db_session.commit()


def test_project_parent_validation(
    db_session: Session, organization: Organization, account: Account
) -> None:
    """Make sure project cannot be its own parent."""
    test_project = Project(
        name=TEST_NAME,
        organization=organization,
        accounts=[account],
    )
    db_session.add(test_project)
    db_session.flush()

    with pytest.raises(ValueError):
        test_project.parent_project = test_project
        db_session.commit()


def test_project_repr(
    db_session: Session, account: Account, organization: Organization
) -> None:
    """Test project string representation."""
    test_project = Project(
        name=TEST_NAME,
        organization=organization,
        accounts=[account],
    )
    db_session.add(test_project)
    db_session.commit()

    expected_repr = (
        f"<Project(id={test_project.id},name='{test_project.name}',"
        f"organization='{organization.name}')>"
    )
    assert repr(test_project) == expected_repr
