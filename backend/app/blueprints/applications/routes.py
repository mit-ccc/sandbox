"""API endpoint for getting a list of applications."""

from typing import Any

from flask import Blueprint, jsonify

applications_bp = Blueprint("applications", __name__)


@applications_bp.route("/applications", methods=["GET"])
def get_applications() -> Any:
    applications = [{"id": 1, "name": "Forage", "url": "/forage/"}]
    return jsonify(applications)
