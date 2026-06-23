"""API endpoints to serve frontend files."""

import os

from flask import Blueprint, Response, current_app, send_from_directory

frontend_bp = Blueprint("frontend", __name__)


@frontend_bp.route("/forage/", defaults={"path": ""})
@frontend_bp.route("/forage/<path:path>")
def forage(path: str) -> Response:
    """Serve a file from the forage folder."""
    return serve_file(folder_name="forage", path=path)


@frontend_bp.route("/", defaults={"path": ""})
@frontend_bp.route("/<path:path>")
def shell(path: str) -> Response:
    """Serve a file from the shell folder."""
    return serve_file(folder_name="shell", path=path)


def serve_file(folder_name: str, path: str) -> Response:
    """
    Serve a file from the static folder.
    If the file does not exist, serve the index.html file.

    Args:
        folder_name: The name of the folder to serve the file from.
        path: The path of the file to serve.

    Returns:
        A Response object with the file content.
    """
    folder = os.path.join(current_app.static_folder or "", folder_name)
    target = (
        path if (path and os.path.exists(os.path.join(folder, path))) else "index.html"
    )
    return send_from_directory(directory=folder, path=target)  # type: ignore[call-arg]
