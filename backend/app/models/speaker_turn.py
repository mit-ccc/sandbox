"""Data model for a speaker turn."""

from datetime import datetime

from sqlalchemy import JSON, ColumnElement, DateTime, Integer, String
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import Mapped, mapped_column

from app.models.conversation import Conversation
from app.models.core import Base, db
from app.models.persona import Persona


class SpeakerTurn(Base):
    """Represents a speaker turn."""

    cortico_id: Mapped[int] = mapped_column(Integer, unique=True)
    index_in_conversation: Mapped[int] = mapped_column(Integer)
    index_in_corpus: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_updated: Mapped[datetime] = mapped_column(DateTime)
    speaker_name: Mapped[str] = mapped_column(String(255))
    word_timestamps: Mapped[list[list[int]]] = mapped_column(JSON, default=list)
    highlights: Mapped[list[int]] = mapped_column(JSON, default=list, nullable=True)
    words: Mapped[list[str]] = mapped_column(JSON, default=list)

    # Relationships
    conversation_id: Mapped[int] = mapped_column(
        db.ForeignKey("conversation.id"), index=True
    )
    conversation: Mapped[Conversation] = db.relationship(back_populates="speaker_turns")  # type: ignore[assignment]
    speaker_id: Mapped[int | None] = mapped_column(db.ForeignKey("persona.id"))
    speaker: Mapped[Persona | None] = db.relationship()  # type: ignore[assignment]

    @hybrid_property
    def duration(self) -> int | None:
        if not self.word_timestamps:
            return None
        return self.word_timestamps[-1][1] - self.word_timestamps[0][0]

    @duration.inplace.expression
    @classmethod
    def _duration_expression(cls) -> ColumnElement[int]:
        return cls.word_timestamps[-1][1] - cls.word_timestamps[0][0]

    @hybrid_property
    def start_ms_from_convo_start(self) -> int | None:
        if not self.word_timestamps:
            return None
        return int(self.word_timestamps[0][0])

    @start_ms_from_convo_start.inplace.expression
    @classmethod
    def _start_ms_expression(cls) -> ColumnElement[int]:
        return cls.word_timestamps[0][0]

    @hybrid_property
    def end_ms_from_convo_start(self) -> int | None:
        if not self.word_timestamps:
            return None
        return int(self.word_timestamps[-1][1])

    @end_ms_from_convo_start.inplace.expression
    @classmethod
    def _end_ms_expression(cls) -> ColumnElement[int]:
        return cls.word_timestamps[-1][1]

    @property
    def is_highlighted(self) -> bool:
        return len(self.highlights) > 0

    def __repr__(self) -> str:
        start = self.word_timestamps[0][0] if self.word_timestamps else None
        end = self.word_timestamps[-1][1] if self.word_timestamps else None
        return self._repr(
            conversation=self.conversation.title,
            speaker=self.speaker_name,
            start=start,
            end=end,
            highlights=self.highlights,
        )
