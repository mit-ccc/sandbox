"""Role and permission related database utilities."""

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.dbutils.utils import managed_commit
from app.models import Account, Permission, Role, db
from app.models.enums import PermissionOperation


def add_permission_to_role(
    permission: Permission, role: Role, commit: bool = True
) -> None:
    """
    Add a permission to a role.

    Args:
        permission: The permission to add
        role: The role to add the permission to
        commit: Whether to commit the transaction (default: True)

    Raises:
        SQLAlchemyError: If database operation fails
    """
    with managed_commit(commit):
        if permission not in role.permissions:
            role.permissions.append(permission)
            db.session.add(role)


def add_user_to_role(role: Role, user: Account, commit: bool = True) -> None:
    """
    Add a user to a role. Role must already exist.

    Args:
        role: The role to add the user to
        user: The user to add to the role
        commit: Whether to commit the transaction (default: True)

    Raises:
        SQLAlchemyError: If database operation fails
    """
    with managed_commit(commit):
        if user not in role.accounts:
            role.accounts.append(user)
            db.session.add(role)


def add_user_to_role_by_name(
    resource: str,
    resource_cortico_id: int,
    role_name: str,
    user: Account,
    commit: bool = True,
) -> Role:
    """
    Add a user to a role by name, resource, and resource ID. Role must already exist.

    Args:
        resource: The resource type
        resource_cortico_id: The Cortico ID of the resource
        role_name: The name of the role to add the user to
        user: The user to add to the role
        commit: Whether to commit the transaction (default: True)

    Raises:
        ValueError: If role not found
        SQLAlchemyError: If database operation fails
    """
    with managed_commit(commit):
        role = get_role_by_name(role_name, resource, resource_cortico_id)
        if not role:
            raise ValueError(
                f"Role '{role_name}' on {resource} {resource_cortico_id} not found"
            )

        add_user_to_role(role, user, commit)
    return role


def create_permission(
    operation: PermissionOperation,
    resource: str,
    resource_cortico_id: int,
    commit: bool = True,
) -> Permission:
    """
    Create a permission.

    Args:
        operation: The operation to perform on the resource
        resource: The resource type
        resource_cortico_id: The Cortico ID of the resource
        commit: Whether to commit the transaction (default: True)

    Returns:
        The created permission object

    Raises:
        ValueError: If resource or resource Cortico ID is invalid
        SQLAlchemyError: If database operation fails
    """
    if not resource.strip():
        raise ValueError("Resource is required")
    if resource_cortico_id < 0 or resource_cortico_id is None:
        raise ValueError(
            f"Valid resource Cortico ID is required, not {resource_cortico_id}"
        )

    permission_data = {
        "resource": resource.strip(),
        "resource_cortico_id": resource_cortico_id,
        "operation": operation,
    }
    with managed_commit(commit):
        permission = Permission(**permission_data)
        db.session.add(permission)
    return permission


def create_role(
    cortico_id: int,
    resource: str,
    resource_cortico_id: int,
    role_name: str,
    commit: bool = True,
) -> Role:
    """
    Create a role.

    Args:
        cortico_id: The Cortico ID of the role
        resource: The resource type
        resource_cortico_id: The Cortico ID of the resource
        role_name: The name of the role
        commit: Whether to commit the transaction (default: True)

    Returns:
        The created role object

    Raises:
        ValueError: If required parameters are missing
        SQLAlchemyError: If database operation fails
    """
    if not cortico_id:
        raise ValueError("Cortico ID is required")
    if not role_name or not role_name.strip():
        raise ValueError("Role name is required")
    if not resource or not resource.strip():
        raise ValueError("Resource is required")

    with managed_commit(commit):
        # Check if role already exists
        existing_role = get_role_by_name(role_name, resource, resource_cortico_id)
        if existing_role:
            return existing_role

        role = Role(
            cortico_id=cortico_id,
            name=role_name.lower().strip(),
            resource=resource.strip(),
            resource_cortico_id=resource_cortico_id,
        )

    return role


def get_or_create_permission(
    operation: PermissionOperation, resource: str, resource_cortico_id: int
) -> Permission:
    """
    Get a permission by operation, resource, and resource ID or create it if it
    doesn't exist.

    Args:
        operation: The operation to perform on the resource
        resource: The resource type
        resource_cortico_id: The Cortico ID of the resource

    Returns:
        The permission object

    Raises:
        ValueError: If required parameters are missing
        SQLAlchemyError: If database operation fails
    """
    if not resource or not resource.strip():
        raise ValueError("Resource is required")
    if resource_cortico_id < 0 or resource_cortico_id is None:
        raise ValueError(
            f"Valid resource Cortico ID is required, not {resource_cortico_id}"
        )

    try:
        permission = get_permission_by_operation(
            operation, resource, resource_cortico_id
        )
        if not permission:
            permission = create_permission(
                operation, resource, resource_cortico_id, commit=True
            )
        return permission
    except SQLAlchemyError:
        raise


def get_or_create_role(
    cortico_id: int,
    resource: str,
    resource_cortico_id: int,
    role_name: str,
) -> Role:
    """
    Get a role by cortico ID, name, resource, and resource ID or create it if it
    doesn't exist.

    Args:
        cortico_id: The Cortico ID of the role
        resource: The resource type
        resource_cortico_id: The Cortico ID of the resource
        role_name: The name of the role

    Returns:
        The role object

    Raises:
        ValueError: If required parameters are missing
        SQLAlchemyError: If database operation fails
    """
    if not cortico_id:
        raise ValueError("Cortico ID is required")
    if not role_name or not role_name.strip():
        raise ValueError("Role name is required")
    if not resource or not resource.strip():
        raise ValueError("Resource is required")
    if resource_cortico_id < 0 or resource_cortico_id is None:
        raise ValueError(
            f"Valid resource Cortico ID is required, not {resource_cortico_id}"
        )

    try:
        role = get_role_by_cortico_id(cortico_id=cortico_id)
        if not role:
            role = create_role(
                cortico_id, resource, resource_cortico_id, role_name, commit=True
            )
        return role
    except SQLAlchemyError:
        raise


def get_permission_by_operation(
    operation: PermissionOperation, resource: str, resource_cortico_id: int
) -> Permission | None:
    """
    Get a permission by operation, resource, and resource ID.

    Args:
        operation: The operation to perform on the resource
        resource: The resource type
        resource_cortico_id: The Cortico ID of the resource

    Returns:
        The permission object or None if not found
    """
    if not resource or not resource.strip():
        return None
    if not resource_cortico_id:
        return None

    query = select(Permission).where(
        Permission.operation == operation,
        Permission.resource == resource.strip(),
        Permission.resource_cortico_id == resource_cortico_id,
    )
    return db.session.execute(query).scalar_one_or_none()


def get_role_by_cortico_id(cortico_id: int) -> Role | None:
    """
    Get a role by Cortico ID.

    Args:
        cortico_id: The Cortico ID of the role to get

    Returns:
        The role object or None if not found
    """
    if not cortico_id:
        return None

    query = select(Role).where(Role.cortico_id == cortico_id)
    return db.session.execute(query).scalar_one_or_none()


def get_role_by_id(role_id: int) -> Role | None:
    """
    Get a role by ID.

    Args:
        role_id: The ID of the role to get

    Returns:
        The role object or None if not found
    """
    if not role_id:
        return None

    query = select(Role).where(Role.id == role_id)
    return db.session.execute(query).scalar_one_or_none()


def get_role_by_name(
    role_name: str, resource: str, resource_cortico_id: int
) -> Role | None:
    """
    Get a role by name, resource, and resource ID.

    Args:
        role_name: The name of the role to get
        resource: The resource type
        resource_cortico_id: The Cortico ID of the resource

    Returns:
        The role object or None if not found
    """

    if not role_name or not role_name.strip():
        return None
    if not resource or not resource.strip():
        return None
    if not resource_cortico_id:
        return None

    query = select(Role).where(
        Role.name == role_name.lower().strip(),
        Role.resource == resource.strip(),
        Role.resource_cortico_id == resource_cortico_id,
    )
    return db.session.execute(query).scalar_one_or_none()


def get_role_permissions(role: Role) -> Sequence[Permission]:
    """
    Get all permissions for a user through their roles.

    Args:
        role: The role to get permissions for

    Returns:
        List of unique permissions (empty if none found)
    """
    if not role:
        return []

    query = (
        select(Permission).join(Role.permissions).where(Role.id == role.id).distinct()
    )
    return db.session.execute(query).scalars().all()


def get_user_permissions(user: Account) -> Sequence[Permission]:
    """
    Get all permissions for a user through their roles.

    Args:
        user: The user to get permissions for

    Returns:
        List of unique permissions (empty if none found)
    """
    if not user:
        return []

    query = (
        select(Permission)
        .join(Role.permissions)
        .join(Role.accounts)
        .where(Account.id == user.id)
        .distinct()
    )
    return db.session.execute(query).scalars().all()


def remove_permission_from_role(
    permission: Permission, role: Role, commit: bool = True
) -> None:
    """
    Remove a permission from a role.

    Args:
        permission: The permission to remove
        role: The role to remove the permission from
        commit: Whether to commit the transaction (default: True)

    Raises:
        ValueError: If required parameters are missing
        SQLAlchemyError: If database operation fails
    """
    with managed_commit(commit):
        if permission in role.permissions:
            role.permissions.remove(permission)
            db.session.add(role)


def remove_user_from_role(role: Role, user: Account, commit: bool = True) -> None:
    """
    Remove a user from a role.

    Args:
        role: The role to remove the user from
        user: The user to remove from the role
        commit: Whether to commit the transaction (default: True)


    Raises:
        ValueError: If required parameters are missing
        SQLAlchemyError: If database operation fails
    """
    with managed_commit(commit):
        if user in role.accounts:
            role.accounts.remove(user)
            db.session.add(role)
