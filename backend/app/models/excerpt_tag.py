"""Data model for an excerpt tag."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Integer
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.schema import UniqueConstraint

from app.models.core import Base, db

if TYPE_CHECKING:
    from app.models.account import Account
    from app.models.excerpt import Excerpt
    from app.models.tag import Tag


class ExcerptTag(Base):
    """Represents a tag attached to an excerpt."""

    added_at_timestamp: Mapped[datetime] = mapped_column(DateTime)
    display_order_index: Mapped[int] = mapped_column(Integer)

    # Relationships
    added_by_account: Mapped["Account"] = db.relationship()  # type: ignore[assignment]
    added_by_account_id: Mapped[int] = mapped_column(db.ForeignKey("account.id"))
    excerpt: Mapped["Excerpt"] = db.relationship(back_populates="tags")  # type: ignore[assignment]
    excerpt_id: Mapped[int] = mapped_column(db.ForeignKey("excerpt.id"))
    tag: Mapped["Tag"] = db.relationship()  # type: ignore[assignment]
    tag_id: Mapped[int] = mapped_column(db.ForeignKey("tag.id"))

    UniqueConstraint("excerpt_id", "tag_id", name="excerpt_tag_uc")

    def __repr__(self) -> str:
        return self._repr(excerpt=self.excerpt, tag=self.tag)
