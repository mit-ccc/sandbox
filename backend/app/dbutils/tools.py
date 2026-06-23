"""Internal tool related database utilities."""

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.dbutils.utils import managed_commit
from app.models import EmailCapture, Tool, db


def create_email_capture(
    email: str,
    tool_id: int,
    commit: bool = True,
) -> EmailCapture:
    """
    Create a new email capture object.

    Args:
        email: The email to capture
        tool_id: The ID of the tool that captured the email
        commit: Whether to commit the transaction (default: True)

    Returns:
        The created email capture object

    Raises:
        ValueError: If required parameters are missing
        SQLAlchemyError: If database operation fails
    """
    if not email or not email.strip():
        raise ValueError("Email is required")
    if not tool_id:
        raise ValueError("Tool ID is required")

    email_capture_data = {
        "created_at": datetime.now(),
        "email": email,
        "entry_tool_id": tool_id,
        "updated_at": datetime.now(),
    }
    with managed_commit(commit):
        email_capture = EmailCapture(**email_capture_data)
        db.session.add(email_capture)
    return email_capture


def create_tool(
    status: str,
    tool_name: str,
    commit: bool = True,
    description: str | None = None,
) -> Tool:
    """
    Create a new tool object.

    Args:
        status: The status of the tool
        tool_name: The name of the tool
        commit: Whether to commit the transaction (default: True)
        description: The description of the tool

    Returns:
        The created tool object
    """
    tool_name = tool_name.strip().lower()
    status = status.strip().lower()
    if not tool_name:
        raise ValueError("Tool name is required")
    if not status:
        raise ValueError("Tool status is required")

    with managed_commit(commit):
        tool = Tool(description=description, name=tool_name, status=status)
        db.session.add(tool)
    return tool


def get_email_capture_by_email(email: str) -> EmailCapture | None:
    """
    Get an email capture by email.

    Args:
        email: The email to get the email capture for

    Returns:
        The email capture object or None if it doesn't exist
    """
    if not email or not email.strip():
        return None

    query = select(EmailCapture).where(EmailCapture.email == email.strip())
    return db.session.execute(query).scalar_one_or_none()


def get_email_capture_by_id(email_capture_id: int) -> EmailCapture | None:
    """
    Get an email capture by ID.

    Args:
        email_capture_id: The ID of the email capture

    Returns:
        The email capture object or None if it doesn't exist
    """
    if not email_capture_id:
        return None

    query = select(EmailCapture).where(EmailCapture.id == email_capture_id)
    return db.session.execute(query).scalar_one_or_none()


def get_email_captures_by_tool_id(tool_id: int) -> Sequence[EmailCapture]:
    """
    Get email captures by tool ID.

    Args:
        tool_id: The ID of the tool

    Returns:
        The list of email capture objects
    """
    if not tool_id:
        return []

    query = select(EmailCapture).where(EmailCapture.entry_tool_id == tool_id)
    return db.session.execute(query).scalars().all()


def get_email_captures_by_tool_name(tool_name: str) -> Sequence[EmailCapture]:
    """
    Get email captures by tool name.

    Args:
        tool_name: The name of the tool

    Returns:
        The list of email capture objects
    """
    if not tool_name or not tool_name.strip():
        return []

    query = select(EmailCapture).where(
        EmailCapture.entry_tool.name == tool_name.strip()
    )
    return db.session.execute(query).scalars().all()


def get_or_create_email_capture(email: str, tool: Tool) -> EmailCapture:
    """
    Get or create a new email capture object.

    Args:
        email: The email to capture
        tool: The tool that captured the email

    Returns:
        The email capture object

    Raises:
        ValueError: If required parameters are missing
        SQLAlchemyError: If database operation fails
    """
    email = email.lower().strip()
    if not email:
        raise ValueError("Email is required")

    try:
        email_capture = get_email_capture_by_email(email)
        if email_capture and (
            email_capture.entry_tool_id != tool.id
            or tool not in email_capture.additional_tools
        ):
            # Already exists in our system, add new tool
            update_email_capture(
                email_capture=email_capture, additional_tools=[tool], commit=True
            )
        else:
            # New visitor to our system
            email_capture = create_email_capture(
                email=email, tool_id=tool.id, commit=True
            )
        return email_capture

    except SQLAlchemyError:
        db.session.rollback()
        raise


def get_or_create_tool(
    commit: bool = True,
    description: str | None = None,
    status: str | None = None,
    tool_id: int | None = None,
    tool_name: str | None = None,
) -> Tool:
    """
    Get or create a tool by ID.

    Args:
        commit: Whether to commit the transaction (default: True)
        description: The description of the tool
        status: The status of the tool
        tool_id: The ID of the tool
        tool_name: The name of the tool

    Returns:
        The tool object

    Raises:
        ValueError: If required parameters are missing
        SQLAlchemyError: If database operation fails
    """
    if not tool_name and not tool_id:
        raise ValueError("Tool name or ID is required")

    tool = None
    if tool_name:
        tool = get_tool_by_name(tool_name)
    elif tool_id:
        tool = get_tool_by_id(tool_id)

    if not tool:
        tool = create_tool(
            commit=commit,
            description=description,
            status=(status or "unknown"),
            tool_name=(tool_name or f"Tool {tool_id}"),
        )

    return tool


def get_tool_by_id(tool_id: int) -> Tool | None:
    """
    Get a tool by ID.

    Args:
        tool_id: The ID of the tool

    Returns:
        The tool object or None if it doesn't exist
    """
    if not tool_id:
        return None

    query = select(Tool).where(Tool.id == tool_id)
    return db.session.execute(query).scalar_one_or_none()


def get_tool_by_name(tool_name: str) -> Tool | None:
    """
    Get a tool by name.

    Args:
        tool_name: The name of the tool

    Returns:
        The tool object or None if it doesn't exist
    """
    if not tool_name or not tool_name.strip():
        return None

    query = select(Tool).where(Tool.name == tool_name.strip())
    return db.session.execute(query).scalar_one_or_none()


def update_email_capture(
    email_capture: EmailCapture,
    additional_tools: list[Tool] | None = None,
    commit: bool = True,
    entry_tool_id: int | None = None,
) -> None:
    """
    Update an email capture object.

    Args:
        email_capture: The email capture object to update
        additional_tools: The additional tools to add to the email capture
        commit: Whether to commit the transaction (default: True)
        entry_tool_id: The ID of the entry tool to set for the email capture

    Raises:
        SQLAlchemyError: If database operation fails
    """
    updated = False

    if entry_tool_id is not None and email_capture.entry_tool_id != entry_tool_id:
        email_capture.entry_tool_id = entry_tool_id
        updated = True

    if additional_tools is not None and not all(
        x in email_capture.additional_tools for x in additional_tools
    ):
        for tool in [
            x for x in additional_tools if x not in email_capture.additional_tools
        ]:
            email_capture.additional_tools.append(tool)
        updated = True

    if updated:
        with managed_commit(commit):
            email_capture.updated_at = datetime.now()
            db.session.add(email_capture)
