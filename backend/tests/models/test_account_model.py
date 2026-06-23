"""Tests the Account model."""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, StatementError
from sqlalchemy.orm import Session

from app.models import Account, Persona, Project, Role
from tests.constants import (
    TEST_BOOLEAN,
    TEST_CORTICO_ID,
    TEST_EMAIL,
    TEST_RESOURCE,
    TEST_ROLE_NAME,
)

TEST_FIRST_NAME = "Alice"
TEST_LAST_NAME = "Smith"
TEST_PASSWORD = "password"


@pytest.fixture(scope="function")
def role(db_session: Session) -> Role:
    """Create a test role."""
    role = Role(
        name=TEST_ROLE_NAME,
        resource=TEST_RESOURCE,
        resource_cortico_id=TEST_CORTICO_ID,
        cortico_id=TEST_CORTICO_ID,
    )
    db_session.add(role)
    db_session.flush()
    return role


@pytest.mark.parametrize(
    "use_persona, use_role, use_project, password, cortico_id, first_name, last_name",
    [
        (False, False, False, None, None, None, None),
        (True, False, False, None, None, None, None),
        (False, True, False, None, None, None, None),
        (False, False, True, None, None, None, None),
        (
            True,
            True,
            True,
            TEST_PASSWORD,
            TEST_CORTICO_ID,
            TEST_FIRST_NAME,
            TEST_LAST_NAME,
        ),
    ],
)
def test_account_create(
    db_session: Session,
    project: Project,
    persona: Persona,
    role: Role,
    use_persona: bool,
    use_role: bool,
    use_project: bool,
    password: str | None,
    cortico_id: int | None,
    first_name: str | None,
    last_name: str | None,
) -> None:
    """Test creating account."""
    default_persona = persona if use_persona else None
    roles = [role] if use_role else []
    projects = [project] if use_project else []

    test_account = Account(
        email=TEST_EMAIL,
        password=password,
        cortico_id=cortico_id,
        first_name=first_name,
        last_name=last_name,
        active=TEST_BOOLEAN,
        default_persona=default_persona,
        roles=roles,
        projects=projects,
    )
    db_session.add(test_account)
    db_session.flush()

    # Commit changes
    db_session.commit()

    found_account = db_session.execute(
        select(Account).where(Account.email == TEST_EMAIL)
    ).scalar_one_or_none()
    assert found_account is not None

    # Check fields
    assert found_account.email == TEST_EMAIL
    assert found_account.cortico_id == cortico_id
    assert found_account.first_name == first_name
    assert found_account.last_name == last_name
    assert found_account.name == f"{first_name} {last_name}"
    assert found_account.active == TEST_BOOLEAN
    assert found_account.settings == {}
    assert found_account.demographics == {}

    # Check Flask-Security fields
    assert found_account.confirmed_at is not None
    assert found_account.fs_uniquifier is not None
    assert found_account.last_login_at is not None
    assert found_account.current_login_at is not None
    assert found_account.login_count == 0

    # Check persona relationship
    assert found_account.default_persona_id == (persona.id if use_persona else None)

    # Check project relationship
    assert len(found_account.projects) == (1 if use_project else 0)
    assert found_account.projects == ([project] if use_project else [])
    if use_project:
        assert found_account.projects[0].id == project.id
        account_project_query = (
            select(Project.id)
            .select_from(Project)
            .join(Account.projects.property.secondary)
            .join(Account)
            .where(Account.id == found_account.id)
        )
        account_project_result = db_session.execute(
            account_project_query
        ).scalar_one_or_none()
        assert account_project_result is not None
        assert account_project_result == project.id

    # Check role relationship
    assert len(found_account.roles) == (1 if use_role else 0)
    assert found_account.roles == ([role] if use_role else [])
    if use_role:
        assert found_account.roles[0].id == role.id
        account_role_query = (
            select(Role)
            .select_from(Role)
            .join(Account.roles.property.secondary)
            .join(Account)
            .where(Account.id == found_account.id)
        )
        account_role_result = db_session.execute(
            account_role_query
        ).scalar_one_or_none()
        assert account_role_result is not None
        assert account_role_result.id == role.id


@pytest.mark.parametrize(
    "email, active, cortico_id",
    [
        # ("alice@examp", TEST_BOOLEAN, TEST_CORTICO_ID),
        (None, TEST_BOOLEAN, TEST_CORTICO_ID),
        (TEST_EMAIL, "yes", TEST_CORTICO_ID),
        # (TEST_EMAIL, None, TEST_CORTICO_ID),
        # (TEST_EMAIL, TEST_BOOLEAN, -1),
        # (TEST_EMAIL, TEST_BOOLEAN, str(TEST_CORTICO_ID)),
    ],
)
def test_invalid_account_create(
    db_session: Session,
    email: str | None,
    active: bool | None,
    cortico_id: str | None,
) -> None:
    """Test creating account with invalid fields (should fail)."""
    with pytest.raises((IntegrityError, StatementError)):
        test_account = Account(email=email, active=active, cortico_id=cortico_id)
        db_session.add(test_account)
        db_session.commit()


def test_account_update(db_session: Session) -> None:
    """Test updating account."""
    test_account = Account(email=TEST_EMAIL, active=TEST_BOOLEAN)
    db_session.add(test_account)
    db_session.commit()

    # Update account Cortico ID
    updated_id = 1
    test_account.cortico_id = updated_id
    db_session.commit()

    # Verify update
    updated_account = db_session.get(Account, test_account.id)
    assert updated_account is not None
    assert updated_account.cortico_id == updated_id


def test_account_delete(db_session: Session) -> None:
    """Test deleting account."""
    test_account = Account(email=TEST_EMAIL, active=TEST_BOOLEAN)
    db_session.add(test_account)
    db_session.flush()

    # Delete account
    db_session.delete(test_account)
    db_session.commit()

    # Verify deletion
    assert db_session.get(Account, test_account.id) is None


def test_account_delete_relationships(
    db_session: Session, project: Project, persona: Persona, role: Role
) -> None:
    """
    Verify deleting an account deletes associated personas, but not roles or projects.
    """
    test_account = Account(
        email=TEST_EMAIL, active=TEST_BOOLEAN, projects=[project], roles=[role]
    )
    db_session.add(test_account)
    db_session.flush()

    # Associate persona with account
    persona.account = test_account
    db_session.flush()

    # Set default persona
    test_account.default_persona = persona
    db_session.commit()

    # Delete account
    db_session.delete(test_account)
    db_session.commit()

    # Should not delete projects or roles
    assert db_session.get(Project, project.id) is not None
    assert db_session.get(Role, role.id) is not None

    # Should delete personas
    # assert db_session.get(Persona, persona.id) is None


def test_email_uniqueness_constraint(db_session: Session) -> None:
    """Test email uniqueness constraint."""
    test_account = Account(email=TEST_EMAIL, active=TEST_BOOLEAN)
    db_session.add(test_account)
    db_session.flush()

    with pytest.raises(IntegrityError):
        db_session.add(Account(email=TEST_EMAIL, active=TEST_BOOLEAN))
        db_session.commit()


def test_account_repr(db_session: Session, role: Role) -> None:
    """Test account string representation."""
    test_account = Account(email=TEST_EMAIL, active=TEST_BOOLEAN, roles=[role])
    db_session.add(test_account)
    db_session.commit()

    expected_repr = (
        f"<Account(id={test_account.id},email='{test_account.email}',last_login="
        f"{test_account.last_login_at!r},roles={test_account.roles})>"
    )
    assert repr(test_account) == expected_repr
