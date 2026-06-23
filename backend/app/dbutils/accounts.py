"""Account and persona related database utilities."""

import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.dbutils.utils import managed_commit
from app.models import Account, Persona, Role, db


def create_or_update_user(
    email: str,
    cortico_id: int | None = None,
    first_name: str | None = None,
    last_name: str | None = None,
) -> Account:
    """
    Create or update a user in the database with data from Cortico API.

    Args:
        email: User's email address
        cortico_id: User's Cortico ID
        first_name: User's first name
        last_name: User's last name

    Returns:
        User account object

    Raises:
        ValueError: If required user data is missing
        SQLAlchemyError: If database operation fails
    """
    if not email or not email.strip():
        raise ValueError("Email is required")

    email = email.lower().strip()

    # Use eager loading to get the user with their default persona
    user = get_user_by_email(email)
    if user:
        # Update existing user without committing
        update_user(
            user=user,
            commit=True,
            cortico_id=cortico_id,
            first_name=first_name,
            last_name=last_name,
        )
    else:
        # Create new user with default persona (handles its own transaction)
        user = create_user_with_persona(email, cortico_id, first_name, last_name)
    return user


def create_persona_for_user(
    user: Account, commit: bool = True, name: str | None = None
) -> Persona:
    """
    Create a persona for a user.

    Args:
        user: The user to create a persona for
        commit: Whether to commit the transaction (default: True)
        name: Optional name for the persona (defaults to user's first name or email)

    Returns:
        The created persona

    Raises:
        ValueError: If user is invalid
        SQLAlchemyError: If database operation fails
    """
    persona_name = name or user.first_name or user.email
    persona_data = {"account": user, "name": persona_name}
    with managed_commit(commit):
        persona = Persona(**persona_data)
        db.session.add(persona)
    return persona


def create_user(
    email: str,
    commit: bool = True,
    cortico_id: int | None = None,
    first_name: str | None = None,
    last_name: str | None = None,
) -> Account:
    """
    Create a user after validation. Note: This creates a user without a persona.
    Consider using create_user_with_persona for complete user setup.

    Args:
        email: The email of the user
        commit: Whether to commit the transaction (default: True)
        cortico_id: The Cortico ID of the user
        first_name: The first name of the user
        last_name: The last name of the user

    Returns:
        The created user account

    Raises:
        ValueError: If required data is missing
        SQLAlchemyError: If database operation fails
    """
    if not email or not email.strip():
        raise ValueError("Email is required")

    user_data = {
        "active": True,
        "cortico_id": cortico_id,
        "email": email,
        "first_name": first_name,
        "fs_uniquifier": str(uuid.uuid4()),
        "last_name": last_name,
    }
    with managed_commit(commit):
        user = Account(**user_data)
        db.session.add(user)
    return user


def create_user_with_persona(
    email: str,
    cortico_id: int | None = None,
    first_name: str | None = None,
    last_name: str | None = None,
    persona_name: str | None = None,
) -> Account:
    """
    Create a user with a default persona in a single transaction.

    Args:
        email: The email of the user
        cortico_id: The Cortico ID of the user
        first_name: The first name of the user
        last_name: The last name of the user
        persona_name: Optional custom name for the persona

    Returns:
        The created user account

    Raises:
        ValueError: If required data is missing
        SQLAlchemyError: If database operation fails
    """
    if not email or not email.strip():
        raise ValueError("Email is required")

    with managed_commit(commit=True):
        email = email.lower().strip()
        user = create_user(
            email,
            commit=False,
            cortico_id=cortico_id,
            first_name=first_name,
            last_name=last_name,
        )
        # Flush to get the user ID for the persona
        db.session.flush()

        # Create default persona
        effective_persona_name = persona_name or first_name or email
        persona = create_persona_for_user(
            commit=False, name=effective_persona_name, user=user
        )
        # Flush to get the persona ID
        db.session.flush()

        # Set default persona
        set_default_persona_for_user(persona=persona, user=user, commit=False)

    return user


def get_user_by_cortico_id(cortico_id: int) -> Account | None:
    """
    Get a user by Cortico ID, eager loading default persona.

    Args:
        cortico_id: The Cortico ID of the user to get

    Returns:
        The user account or None if not found
    """
    if not cortico_id:
        return None

    query = (
        select(Account)
        .options(selectinload(Account.default_persona))
        .where(Account.cortico_id == cortico_id)
    )
    return db.session.execute(query).scalar_one_or_none()


def get_user_by_email(email: str) -> Account | None:
    """
    Get a user by email, eager loading default persona.

    Args:
        email: The email of the user to get

    Returns:
        The user account or None if not found
    """
    if not email or not email.strip():
        return None

    query = (
        select(Account)
        .options(selectinload(Account.default_persona))
        .where(Account.email == email.lower().strip())
    )
    return db.session.execute(query).scalar_one_or_none()


def get_user_by_id(user_id: int) -> Account | None:
    """
    Get a user by primary key ID, eager loading default persona.

    Args:
        user_id: The ID of the user to get

    Returns:
        The user account or None if not found
    """
    query = (
        select(Account)
        .options(selectinload(Account.default_persona))
        .where(Account.id == user_id)
    )
    return db.session.execute(query).scalar_one_or_none()


def get_user_roles(account: Account) -> Sequence[Role]:
    """
    Get all roles for an account, eager loading permissions.

    Args:
        account: The account to get roles for

    Returns:
        List of roles (empty if none found)
    """
    if not account:
        return []

    query = (
        select(Role)
        .join(Role.accounts)
        .where(Account.id == account.id)
        .options(selectinload(Role.permissions))
    )
    return db.session.execute(query).scalars().all()


def set_default_persona_for_user(
    persona: Persona, user: Account, commit: bool = True
) -> None:
    """
    Set the default persona for a user.

    Args:
        persona: The persona to set as the default
        user: The user to set the default persona for
        commit: Whether to commit the transaction (default: True)

    Raises:
        ValueError: If persona does not belong to the user
        SQLAlchemyError: If database operation fails
    """
    if persona.account_id != user.id:
        raise ValueError("Persona must belong to the user")

    with managed_commit(commit):
        user.default_persona = persona
        db.session.add(user)


def update_user(
    user: Account,
    commit: bool = True,
    cortico_id: int | None = None,
    first_name: str | None = None,
    last_name: str | None = None,
) -> None:
    """
    Update a user's Cortico data.

    Args:
        user: The user to update
        commit: Whether to commit the transaction (default: True)
        cortico_id: The Cortico ID of the user
        first_name: The first name of the user
        last_name: The last name of the user

    Raises:
        SQLAlchemyError: If database operation fails
    """
    name_changed = False
    updated = False

    if cortico_id is not None and user.cortico_id != cortico_id:
        user.cortico_id = cortico_id
        updated = True
    if first_name is not None and user.first_name != first_name:
        user.first_name = first_name
        name_changed = True
        updated = True
    if last_name is not None and user.last_name != last_name:
        user.last_name = last_name
        name_changed = True
        updated = True

    if updated:
        with managed_commit(commit):
            # Update default persona name if name changed and persona exists
            if name_changed and user.default_persona and first_name:
                user.default_persona.name = first_name
