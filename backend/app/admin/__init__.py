"""Flask-Admin interface."""

from typing import Any

from flask import Flask, abort, redirect, request, url_for
from flask_admin import Admin, AdminIndexView
from flask_admin.contrib.sqla import ModelView
from flask_admin.theme import Bootstrap4Theme
from flask_security import current_user
from sqlalchemy import inspect

from app import db
from app.models import Account, Organization, Tool
from app.services.common import remove_organization_tools
from app.services.common_tasks import process_org_tools_wait_for_unlock
from app.services.cortico_sync_tasks import sync_organization


# Custom ModelView that integrates with Flask-Security for access control
class SecureModelView(ModelView):
    def _handle_view(self, name: str, **kwargs: Any) -> Any:
        """
        Redirect users when a view is not accessible.
        """
        if not self.is_accessible():
            return redirect(url_for("security.login", next=request.url))

    def is_accessible(self) -> Any:
        """
        Check is current user can access this view.
        """
        return (
            current_user.is_active
            and current_user.is_authenticated
            and (current_user.has_role("admin") or current_user.has_role("super_admin"))
        )


# Defines views displayed in the admin interface
class OrganizationModelView(SecureModelView):
    can_create = True
    can_edit = True
    can_delete = True

    column_filters = ["tools"]
    # Custom formatters for relationship columns
    column_formatters = {
        "tools": lambda _view, _ctx, model, _name: (
            ", ".join(tool.name for tool in model.tools) if model.tools else ""
        ),
    }
    # Give the virtual column a nicer label
    column_labels = {"tools": "Tools"}
    column_list = ["name", "cortico_id", "tools"]
    column_searchable_list = ["name", "cortico_id"]

    def after_model_change(
        self, form: Any, model: Organization, is_created: bool
    ) -> None:
        """Process added/removed tools after model updated in database."""
        if self._added_tools:
            # Sync to make sure up to date before processing tools
            sync_organization.apply_async(
                args=[model.to_dict(), current_user.id],
                link=process_org_tools_wait_for_unlock.si(
                    organization_id=model.id,
                    tool_names=list(self._added_tools),
                    user_id=current_user.id,
                ),
            )
        if self._removed_tools:
            remove_organization_tools(
                organization_id=model.id,
                removed_tools=list(self._removed_tools),
            )

    def on_model_change(self, form: Any, model: Organization, is_created: bool) -> None:
        """Determine added/removed tools before model is updated in database."""
        if not is_created and model.id:
            # Get added/removed tools from SQLAlchemy history
            history = inspect(model).attrs.tools.history
            self._added_tools = {tool.name for tool in history.added}
            self._removed_tools = {tool.name for tool in history.deleted}
        else:
            self._added_tools = {tool.name for tool in model.tools}
            self._removed_tools = set[str]()


# Custom AdminIndexView that integrates with Flask-Security for access control
class SecureAdminIndexView(AdminIndexView):
    def _handle_view(self, name: str, **kwargs: Any) -> Any:
        if not self.is_accessible():
            if current_user.is_authenticated:
                abort(403)  # Forbidden
            return redirect(url_for("security.login", next=request.url))

    def is_accessible(self) -> Any:
        return (
            current_user.is_active
            and current_user.is_authenticated
            and (current_user.has_role("admin") or current_user.has_role("super_admin"))
        )

    def is_visible(self) -> bool:
        """Hide this view from the navbar menu."""
        return False


class ToolModelView(SecureModelView):
    can_create = True
    can_edit = True
    can_delete = True
    column_filters = ["status"]
    column_list = ["name", "status", "description"]
    column_searchable_list = ["name", "status", "description"]


class UserModelView(SecureModelView):
    can_create = True
    can_edit = True
    can_delete = True

    column_filters = ["active", "projects"]
    # Custom formatters for relationship columns
    column_formatters = {
        "organizations": lambda _view, _ctx, organization_model, _name: (
            ", ".join(
                sorted(
                    {
                        project.organization.name
                        for project in organization_model.projects
                        if project.organization
                    }
                )
            )
            if organization_model.projects
            else ""
        ),
    }
    # Give the virtual column a nicer label
    column_labels = {"organizations": "Organizations"}
    # Display only the following columns
    column_list = [
        "first_name",
        "last_name",
        "email",
        "cortico_id",
        "active",
        "organizations",
    ]
    column_searchable_list = ["email", "cortico_id"]
    # Format account creation form fields
    form_columns = ("email", "first_name", "last_name", "cortico_id", "projects")


def init_admin(app: Flask) -> Admin:
    admin = Admin(
        app,
        name="CCC Sandbox Admin",
        theme=Bootstrap4Theme(swatch="spacelab"),
        index_view=SecureAdminIndexView(
            name="", template="admin/index.html", url="/admin"
        ),
    )

    # Add the views to teh admin interface
    admin.add_view(UserModelView(Account, db.session))
    admin.add_view(OrganizationModelView(Organization, db.session))
    admin.add_view(ToolModelView(Tool, db.session))
    return admin
