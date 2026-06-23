"""Tests the Role model."""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Account, Permission, Project, Role
from tests.constants import (
    TEST_CORTICO_ID,
    TEST_OPERATION,
    TEST_RESOURCE,
    TEST_ROLE_NAME,
)

TEST_RESOURCE_CORTICO_ID = TEST_CORTICO_ID + 1


@pytest.fixture(scope="function")
def permission(db_session: Session) -> Permission:
    """Create a test permission."""
    permission = Permission(
        operation=TEST_OPERATION,
        resource=TEST_RESOURCE,
        resource_cortico_id=TEST_RESOURCE_CORTICO_ID,
    )
    db_session.add(permission)
    db_session.flush()
    return permission


@pytest.mark.parametrize(
    "use_project, use_permission, use_account",
    [
        (False, False, False),
        (True, False, False),
        (False, True, False),
        (False, False, True),
    ],
)
def test_role_create(
    db_session: Session,
    account: Account,
    permission: Permission,
    project: Project,
    use_project: bool,
    use_permission: bool,
    use_account: bool,
) -> None:
    """Test creating role."""
    test_role = Role(
        name=TEST_ROLE_NAME,
        resource=TEST_RESOURCE,
        resource_cortico_id=TEST_RESOURCE_CORTICO_ID,
        cortico_id=TEST_CORTICO_ID,
        project=project if use_project else None,
        accounts=[account] if use_account else [],
        permissions=[permission] if use_permission else [],
    )
    db_session.add(test_role)
    db_session.commit()

    found_role = db_session.execute(
        select(Role).where(Role.name == TEST_ROLE_NAME)
    ).scalar_one_or_none()
    assert found_role is not None

    # Check fields
    assert found_role.name == TEST_ROLE_NAME
    assert found_role.resource == TEST_RESOURCE
    assert found_role.resource_cortico_id == TEST_RESOURCE_CORTICO_ID
    assert found_role.cortico_id == TEST_CORTICO_ID

    # Check relationships
    assert found_role.project_id == (project.id if use_project else None)
    assert len(found_role.accounts) == (1 if use_account else 0)
    assert found_role.accounts == ([account] if use_account else [])
    if use_account:
        assert found_role.accounts[0].id == account.id
    assert len(found_role.permissions) == (1 if use_permission else 0)
    assert found_role.permissions == ([permission] if use_permission else [])
    if use_permission:
        assert found_role.permissions[0].id == permission.id


@pytest.mark.parametrize(
    "name, resource, resource_cortico_id, cortico_id",
    [
        (None, TEST_RESOURCE, TEST_RESOURCE_CORTICO_ID, TEST_CORTICO_ID),
        (TEST_ROLE_NAME, None, TEST_RESOURCE_CORTICO_ID, TEST_CORTICO_ID),
        (TEST_ROLE_NAME, TEST_RESOURCE, None, TEST_CORTICO_ID),
        # (TEST_ROLE_NAME, TEST_RESOURCE, -1, TEST_CORTICO_ID),
        # (TEST_ROLE_NAME, TEST_RESOURCE, "1", TEST_CORTICO_ID),
        (TEST_ROLE_NAME, TEST_RESOURCE, TEST_RESOURCE_CORTICO_ID, None),
        # (TEST_ROLE_NAME, TEST_RESOURCE, TEST_RESOURCE_CORTICO_ID, -1),
        # (TEST_ROLE_NAME, TEST_RESOURCE, TEST_RESOURCE_CORTICO_ID, "1"),
    ],
)
def test_invalid_role_create(
    db_session: Session,
    name: str,
    resource: str,
    resource_cortico_id: int,
    cortico_id: int,
) -> None:
    """Test creating role with invalid fields (should fail)."""
    with pytest.raises(IntegrityError):
        test_role = Role(
            name=name,
            resource=resource,
            resource_cortico_id=resource_cortico_id,
            cortico_id=cortico_id,
        )
        db_session.add(test_role)
        db_session.commit()


def test_role_update(db_session: Session) -> None:
    """Test updating role."""
    test_role = Role(
        name=TEST_ROLE_NAME,
        resource=TEST_RESOURCE,
        resource_cortico_id=TEST_RESOURCE_CORTICO_ID,
        cortico_id=TEST_CORTICO_ID,
    )
    db_session.add(test_role)
    db_session.commit()

    # Update role resource
    updated_resource = f"{TEST_RESOURCE}_updated"
    test_role.resource = updated_resource
    db_session.commit()

    # Verify update
    updated_role = db_session.get(Role, test_role.id)
    assert updated_role is not None
    assert updated_role.resource == updated_resource


def test_role_delete(db_session: Session) -> None:
    """Test deleting role."""
    test_role = Role(
        name=TEST_ROLE_NAME,
        resource=TEST_RESOURCE,
        resource_cortico_id=TEST_RESOURCE_CORTICO_ID,
        cortico_id=TEST_CORTICO_ID,
    )
    db_session.add(test_role)
    db_session.commit()

    # Delete role
    db_session.delete(test_role)
    db_session.commit()

    # Check role is deleted
    assert db_session.get(Role, test_role.id) is None


def test_not_cascading_role_delete(
    db_session: Session, account: Account, permission: Permission, project: Project
) -> None:
    """Verify deleting role does not cascade to account, permission, or project."""
    test_role = Role(
        name=TEST_ROLE_NAME,
        resource=TEST_RESOURCE,
        resource_cortico_id=TEST_RESOURCE_CORTICO_ID,
        cortico_id=TEST_CORTICO_ID,
        project=project,
        accounts=[account],
        permissions=[permission],
    )
    db_session.add(test_role)
    db_session.commit()

    db_session.delete(test_role)
    db_session.commit()

    # Should not delete account, permission, or project
    assert db_session.get(Account, account.id) is not None
    assert db_session.get(Permission, permission.id) is not None
    assert db_session.get(Project, project.id) is not None


def test_role_repr(db_session: Session, project: Project) -> None:
    """Test role string representation."""
    test_role = Role(
        name=TEST_ROLE_NAME,
        resource=TEST_RESOURCE,
        resource_cortico_id=TEST_RESOURCE_CORTICO_ID,
        cortico_id=TEST_CORTICO_ID,
        project=project,
    )
    db_session.add(test_role)
    db_session.commit()

    expected_repr = (
        f"<Role(id={test_role.id},name='{TEST_ROLE_NAME}',project={project})>"
    )
    assert repr(test_role) == expected_repr
