"""Blueprints for the application."""

from app.blueprints.applications import applications_bp
from app.blueprints.auth import auth_bp
from app.blueprints.forage import forage_bp
from app.blueprints.frontend import frontend_bp

__all__ = ["applications_bp", "auth_bp", "frontend_bp", "forage_bp"]
