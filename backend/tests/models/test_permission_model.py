"""Tests the Permission model."""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Permission
from app.models.enums import PermissionOperation
from tests.constants import TEST_CORTICO_ID, TEST_OPERATION, TEST_RESOURCE


def test_permission_create(db_session: Session) -> None:
    """Test creating permission."""
    test_permission = Permission(
        operation=TEST_OPERATION,
        resource=TEST_RESOURCE,
        resource_cortico_id=TEST_CORTICO_ID,
    )
    db_session.add(test_permission)
    db_session.commit()

    found_permission = db_session.execute(
        select(Permission).where(
            Permission.operation == TEST_OPERATION,
            Permission.resource == TEST_RESOURCE,
            Permission.resource_cortico_id == TEST_CORTICO_ID,
        )
    ).scalar_one_or_none()
    assert found_permission is not None

    # Check fields
    assert found_permission.operation == PermissionOperation(TEST_OPERATION)
    assert found_permission.resource == TEST_RESOURCE
    assert found_permission.resource_cortico_id == TEST_CORTICO_ID


@pytest.mark.parametrize(
    "operation, resource, resource_cortico_id",
    [
        # ("", TEST_RESOURCE, TEST_CORTICO_ID),
        (None, TEST_RESOURCE, TEST_CORTICO_ID),
        # ("invalid_operation", TEST_RESOURCE, TEST_CORTICO_ID),
        # (TEST_OPERATION, "", TEST_CORTICO_ID),
        (TEST_OPERATION, None, TEST_CORTICO_ID),
        # (TEST_OPERATION, TEST_RESOURCE, -1),
        (TEST_OPERATION, TEST_RESOURCE, None),
        # (TEST_OPERATION, TEST_RESOURCE, "1"),
    ],
)
def test_invalid_permission_create(
    db_session: Session,
    operation: PermissionOperation,
    resource: str,
    resource_cortico_id: int,
) -> None:
    """Test creating permission with invalid data (should fail)."""
    with pytest.raises(IntegrityError):
        test_permission = Permission(
            operation=operation,
            resource=resource,
            resource_cortico_id=resource_cortico_id,
        )
        db_session.add(test_permission)
        db_session.commit()


def test_permission_update(db_session: Session) -> None:
    """Test updating permission."""
    test_permission = Permission(
        operation=TEST_OPERATION,
        resource=TEST_RESOURCE,
        resource_cortico_id=TEST_CORTICO_ID,
    )
    db_session.add(test_permission)
    db_session.commit()

    # Update permission
    updated_resource = f"{TEST_RESOURCE}_updated"
    test_permission.resource = updated_resource
    db_session.commit()

    # Verify update
    updated_permission = db_session.get(Permission, test_permission.id)
    assert updated_permission is not None
    assert updated_permission.resource == updated_resource


def test_permission_delete(db_session: Session) -> None:
    """Test deleting permission."""
    test_permission = Permission(
        operation=TEST_OPERATION,
        resource=TEST_RESOURCE,
        resource_cortico_id=TEST_CORTICO_ID,
    )
    db_session.add(test_permission)
    db_session.commit()

    # Delete permission
    db_session.delete(test_permission)
    db_session.commit()

    # Verify deletion
    assert db_session.get(Permission, test_permission.id) is None


def test_permission_repr(db_session: Session) -> None:
    """Test permission string representation."""
    test_permission = Permission(
        operation=TEST_OPERATION,
        resource=TEST_RESOURCE,
        resource_cortico_id=TEST_CORTICO_ID,
    )
    db_session.add(test_permission)
    db_session.commit()

    expected_repr = (
        f"<Permission(operation=<{test_permission.operation}: "
        f"'{test_permission.operation.value}'>,"
        f"resource='{test_permission.resource} {test_permission.resource_cortico_id}')>"
    )
    assert repr(test_permission) == expected_repr
