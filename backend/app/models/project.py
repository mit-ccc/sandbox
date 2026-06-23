"""Data model for a project."""

from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, Integer, LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column, validates

from app.models.account import Account
from app.models.core import Base, db

if TYPE_CHECKING:
    from app.models.conversation import Conversation
    from app.models.organization import Organization


class Project(Base):
    """Represents a project within an organization."""

    context_window: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cortico_id: Mapped[int | None] = mapped_column(Integer)
    cortico_resource_type: Mapped[str | None] = mapped_column(String(90))
    description: Mapped[str | None] = mapped_column(String(200))
    faiss_index: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    name: Mapped[str] = mapped_column(String(90))
    processing: Mapped[bool] = mapped_column(Boolean, default=False)

    # Relationships
    accounts: Mapped[list["Account"]] = db.relationship(
        secondary="account_project", back_populates="projects"
    )  # type: ignore[assignment]
    conversations: Mapped[list["Conversation"]] = db.relationship(
        secondary="project_conversation", back_populates="projects"
    )  # type: ignore[assignment]
    organization_id: Mapped[int] = mapped_column(db.ForeignKey("organization.id"))
    organization: Mapped["Organization"] = db.relationship(
        back_populates="projects",
    )  # type: ignore[assignment]
    parent_project_id: Mapped[int | None] = mapped_column(db.ForeignKey("project.id"))
    parent_project: Mapped[Optional["Project"]] = db.relationship(
        foreign_keys=[parent_project_id], remote_side="Project.id"
    )  # type: ignore[assignment]

    @validates("parent_project")
    def validate_parent_project(self, key: str, parent_project: "Project") -> "Project":
        if parent_project and parent_project.id == self.id:
            raise ValueError("Project cannot be its own parent.")
        return parent_project

    def __repr__(self) -> str:
        return self._repr(
            id=self.id, name=self.name, organization=self.organization.name
        )
