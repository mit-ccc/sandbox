"""Data model for an excerpt within a medley."""

from typing import TYPE_CHECKING

from sqlalchemy import Integer
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.schema import UniqueConstraint

from app.models.core import Base, db

if TYPE_CHECKING:
    from app.models.account import Account
    from app.models.excerpt import Excerpt
    from app.models.medley import Medley


class MedleyExcerpt(Base):
    """Represents an excerpt within a medley."""

    end_ms_from_convo_start: Mapped[int] = mapped_column(Integer)
    start_ms_from_convo_start: Mapped[int] = mapped_column(Integer)
    track_order_index: Mapped[int] = mapped_column(Integer)

    # Relationships
    added_by_account: Mapped["Account"] = db.relationship()  # type: ignore[assignment]
    added_by_account_id: Mapped[int] = mapped_column(db.ForeignKey("account.id"))
    excerpt: Mapped["Excerpt"] = db.relationship()  # type: ignore[assignment]
    excerpt_id: Mapped[int] = mapped_column(db.ForeignKey("excerpt.id"))
    medley: Mapped["Medley"] = db.relationship(back_populates="excerpts")  # type: ignore[assignment]
    medley_id: Mapped[int] = mapped_column(db.ForeignKey("medley.id"))

    UniqueConstraint("excerpt_id", "medley_id", name="medley_excerpt_uc")

    def __repr__(self) -> str:
        return self._repr(medley_id=self.medley_id, excerpt=self.excerpt)
