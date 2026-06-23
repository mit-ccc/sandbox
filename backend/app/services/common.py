"""Common services for the application."""

from flask import current_app

from app.dbutils.tools import get_or_create_email_capture, get_or_create_tool


def capture_email(
    email: str,
    tool_name: str,
    tool_status: str = "active",
    tool_description: str | None = None,
) -> bool:
    """
    Capture an email from a tool by tool name.

    Args:
        email: The email to capture
        tool_name: The name of the tool that captured the email
        tool_status: The status of the tool (default: "active")
        tool_description: The description of the tool (default: None)

    Returns:
        True if the email was captured, False otherwise
    """
    current_app.logger.info(f"Capturing email: {email} for tool: {tool_name}")
    tool_name = tool_name.strip().lower()
    if not tool_name:
        current_app.logger.warning(
            f"Invalid tool name: {tool_name}, email capture failed: {email}"
        )
        return False

    try:
        tool = get_or_create_tool(
            tool_name=tool_name, status=tool_status, description=tool_description
        )
    except Exception:
        current_app.logger.warning(
            f"Error getting tool {tool_name}, email capture failed: {email}"
        )
        return False

    try:
        get_or_create_email_capture(email, tool)
        return True
    except Exception as e:
        current_app.logger.warning(
            f"Error creating email capture for {email} with tool {tool_name}: {str(e)}"
        )
        return False


def process_new_organization_tools(
    added_tools: list[str],
    organization_id: int,
    user_id: int,
) -> None:
    """
    Called after sync_organization task completes.
    Kicks off Forage processing for the organization.

    Args:
        user_id: The ID of the user to process tools for
        organization_id: The CCC ID of the organization to process tools for
        added_tools: The names of the tools to add
    """
    from app.services.forage_processing_tasks import process_organization

    if added_tools:
        process_organization.delay(organization_id, user_id)


def remove_organization_tools(
    organization_id: int,
    removed_tools: list[str],
) -> None:
    """
    Removes organization from Forage.

    Args:
        organization_id: The ID of the organization to remove tools for
        removed_tools: The names of the tools to remove
    """
    from app.services.forage_processing_tasks import remove_organization

    current_app.logger.info(
        f"Removing organization {organization_id} from tools: {removed_tools}"
    )
    if removed_tools:
        remove_organization.delay(organization_id)
