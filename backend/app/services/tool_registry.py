"""Central registry for tool processors."""

from typing import Any, Protocol

_TOOL_PROCESSORS: dict[str, dict[str, Any]] = {}


class TaskLike(Protocol):
    """Protocol for Celery-like task objects that support .delay()."""

    def delay(self, *args: Any, **kwargs: Any) -> Any: ...


def register_tool_processor(
    tool_name: str,
    add_handler: TaskLike,
    remove_handler: TaskLike | None = None,
) -> None:
    """
    Register handlers for a tool.

    Args:
        tool_name: The name of the tool to register
        add_handler: The task to call when adding the tool (must have .delay())
        remove_handler: The task to call when removing the tool (must have .delay())
    """
    _TOOL_PROCESSORS[tool_name] = {"add": add_handler, "remove": remove_handler}


def get_tool_processor(tool_name: str) -> dict[str, TaskLike | None] | None:
    """
    Get registered handlers for a tool.

    Args:
        tool_name: The name of the tool to get the handlers for

    Returns:
        The handlers for the tool or None if the tool is not registered
    """
    return _TOOL_PROCESSORS.get(tool_name)


def get_all_tools() -> list[str]:
    """
    Get all registered tools.

    Returns:
        A list of all registered tool names
    """
    return list(_TOOL_PROCESSORS.keys())
