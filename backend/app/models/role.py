"""Data model for a role."""

from typing import TYPE_CHECKING, Optional

from flask_security import RoleMixin
from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.core import Base, db

if TYPE_CHECKING:
    from app.models.account import Account
    from app.models.organization import Organization
    from app.models.permission import Permission
    from app.models.project import Project


class Role(Base, RoleMixin):
    """Represents a role. Tied to a project or organization."""

    cortico_id: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String(50))
    resource: Mapped[str] = mapped_column(String(90))
    resource_cortico_id: Mapped[int] = mapped_column(Integer)

    # Relationships
    accounts: Mapped[list["Account"]] = db.relationship(
        secondary="account_role", back_populates="roles"
    )  # type: ignore[assignment]
    organization_id: Mapped[int | None] = mapped_column(
        db.ForeignKey("organization.id")
    )
    organization: Mapped[Optional["Organization"]] = db.relationship()  # type: ignore[assignment]  # noqa: E501
    permissions: Mapped[list["Permission"]] = db.relationship(
        secondary="role_permission"
    )  # type: ignore[assignment]
    project_id: Mapped[int | None] = mapped_column(db.ForeignKey("project.id"))
    project: Mapped[Optional["Project"]] = db.relationship()  # type: ignore[assignment]

    def __repr__(self) -> str:
        return self._repr(id=self.id, name=self.name, project=self.project)
