"""Data model for a board."""

from typing import TYPE_CHECKING

from sqlalchemy import Enum, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.core import Base, db
from app.models.enums import Visibility

if TYPE_CHECKING:
    from app.models.excerpt import Excerpt
    from app.models.project import Project


class Board(Base):
    """Represents a collection of excerpts. Similar to a Pinterest board."""

    description: Mapped[str | None] = mapped_column(String(200))
    title: Mapped[str] = mapped_column(String(90))
    visibility: Mapped[Visibility] = mapped_column(Enum(Visibility))

    # Relationships
    excerpts: Mapped[list["Excerpt"]] = db.relationship(secondary="board_excerpt")  # type: ignore[assignment]
    project: Mapped["Project"] = db.relationship()  # type: ignore[assignment]
    project_id: Mapped[int] = mapped_column(db.ForeignKey("project.id"))

    def __repr__(self) -> str:
        return self._repr(id=self.id, title=self.title, excerpts=self.excerpts)
