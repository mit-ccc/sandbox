"""Data model for an organization."""

from typing import TYPE_CHECKING

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.core import Base, db

if TYPE_CHECKING:
    from app.models.project import Project
    from app.models.tool import Tool


class Organization(Base):
    """Represents an organization using the CCC Sandbox."""

    cortico_id: Mapped[int | None] = mapped_column(Integer)
    description: Mapped[str | None] = mapped_column(String(200))
    name: Mapped[str] = mapped_column(String(90), unique=True)

    # Relationships
    projects: Mapped[list["Project"]] = db.relationship()  # type: ignore[assignment]
    tools: Mapped[list["Tool"]] = db.relationship(secondary="organization_tool")  # type: ignore[assignment]

    def __repr__(self) -> str:
        return self._repr(
            id=self.id, name=self.name, tools=[tool.name for tool in self.tools]
        )
