"""Data model for an excerpt."""

from datetime import datetime
from typing import TYPE_CHECKING, Any, Optional

from sqlalchemy import JSON, Boolean, DateTime, Enum, Integer, String
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.schema import CheckConstraint
from sqlalchemy.sql.elements import ColumnElement

from app.models.core import Base, db
from app.models.enums import Visibility

if TYPE_CHECKING:
    from app.models.account import Account
    from app.models.conversation import Conversation
    from app.models.excerpt_tag import ExcerptTag
    from app.models.media import Media
    from app.models.persona import Persona


class Excerpt(Base):
    """Represents an excerpt of a conversation."""

    automatically_generated: Mapped[bool] = mapped_column(Boolean, default=False)
    cortico_highlight_id: Mapped[int | None] = mapped_column(Integer)
    cortico_snippet_ids: Mapped[list[int]] = mapped_column(JSON, default=list)
    end_ms_from_convo_start: Mapped[int] = mapped_column(Integer)
    last_updated: Mapped[datetime] = mapped_column(DateTime)
    notes: Mapped[str | None] = mapped_column(String)
    share_location: Mapped[str | None] = mapped_column(String(90))
    share_text: Mapped[str | None] = mapped_column(String)
    start_ms_from_convo_start: Mapped[int] = mapped_column(Integer)
    transcript: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    transformed: Mapped[bool] = mapped_column(Boolean, default=False)
    visibility: Mapped[Visibility] = mapped_column(Enum(Visibility))

    # Relationships
    additional_speaker_personas: Mapped[list["Persona"]] = db.relationship(
        secondary="excerpt_additional_speaker_persona"
    )  # type: ignore[assignment]
    audio: Mapped["Media"] = db.relationship()  # type: ignore[assignment]
    audio_id: Mapped[int] = mapped_column(db.ForeignKey("media.id"))
    conversation_record: Mapped["Conversation"] = db.relationship()  # type: ignore[assignment]  # noqa: E501
    conversation_record_id: Mapped[int] = mapped_column(
        db.ForeignKey("conversation.id")
    )
    creator_account: Mapped["Account"] = db.relationship()  # type: ignore[assignment]
    creator_account_id: Mapped[int] = mapped_column(db.ForeignKey("account.id"))
    original_excerpt_id: Mapped[int | None] = mapped_column(db.ForeignKey("excerpt.id"))
    original_excerpt: Mapped[Optional["Excerpt"]] = db.relationship(
        foreign_keys=[original_excerpt_id], remote_side="Excerpt.id"
    )  # type: ignore[assignment]
    primary_speaker_persona: Mapped["Persona"] = db.relationship()  # type: ignore[assignment]  # noqa: E501
    primary_speaker_persona_id: Mapped[int] = mapped_column(db.ForeignKey("persona.id"))
    tags: Mapped[list["ExcerptTag"]] = db.relationship(
        back_populates="excerpt", cascade="all, delete-orphan"
    )  # type: ignore[assignment]

    CheckConstraint(end_ms_from_convo_start > start_ms_from_convo_start)

    @hybrid_property
    def duration(self) -> int:
        return self.end_ms_from_convo_start - self.start_ms_from_convo_start

    @duration.inplace.expression
    @classmethod
    def _duration_expression(cls) -> ColumnElement[int]:
        return cls.end_ms_from_convo_start - cls.start_ms_from_convo_start

    def __repr__(self) -> str:
        return self._repr(
            id=self.id,
            location=self.share_location,
            convo=self.conversation_record,
            transformed=self.transformed,
        )
