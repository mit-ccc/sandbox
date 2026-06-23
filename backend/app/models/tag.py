"""Data model for a tag."""

from typing import TYPE_CHECKING, Optional

from sqlalchemy import Enum, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, validates

from app.models.core import HEX_COLOR_PATTERN, Base, db
from app.models.enums import TagType

if TYPE_CHECKING:
    from app.models.account import Account
    from app.models.project import Project


class Tag(Base):
    """Represents a code/tag."""

    color: Mapped[str] = mapped_column(String(7))
    description: Mapped[str] = mapped_column(String(200))
    display_order_index: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String(90))
    type: Mapped[TagType] = mapped_column(Enum(TagType))

    # Relationships
    creator_account_id: Mapped[int] = mapped_column(db.ForeignKey("account.id"))
    creator_account: Mapped["Account"] = db.relationship()  # type: ignore[assignment]
    parent_tag_id: Mapped[int | None] = mapped_column(db.ForeignKey("tag.id"))
    parent_tag: Mapped[Optional["Tag"]] = db.relationship(
        backref="child_tags", remote_side="Tag.id"
    )  # type: ignore[assignment]
    project_id: Mapped[int] = mapped_column(db.ForeignKey("project.id"))
    project: Mapped["Project"] = db.relationship()  # type: ignore[assignment]

    @validates("color")
    def validate_color(self, key: str, color: str) -> str:
        if not HEX_COLOR_PATTERN.match(color):
            raise ValueError(
                f"Invalid color hex code: {color}. Must be in the "
                "format #RRGGBB or #RGB."
            )
        return color

    def __repr__(self) -> str:
        return self._repr(
            id=self.id, name=self.name, type=self.type, project=self.project
        )
