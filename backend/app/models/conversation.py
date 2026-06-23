"""Data model for a conversation."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.core import Base, db

if TYPE_CHECKING:
    from app.models.conversation_guide import ConversationGuide
    from app.models.conversation_participant import ConversationParticipantPersona
    from app.models.project import Project
    from app.models.speaker_turn import SpeakerTurn


class Conversation(Base):
    """
    Represents a conversation record.

    Doesn't include the following fields because they're accessible via the API:
        - location
        - start (s)
        - end (s)
        - transcript
        - audio
        - language
    """

    cortico_id: Mapped[int | None] = mapped_column(Integer)
    last_updated: Mapped[datetime] = mapped_column(DateTime)
    recording_platform: Mapped[str] = mapped_column(String(50))
    start_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    title: Mapped[str] = mapped_column(String(255))
    conversation_metadata: Mapped[str | None] = mapped_column(
        String(2048), nullable=True
    )

    # Relationships
    conversation_guide: Mapped[Optional["ConversationGuide"]] = db.relationship()  # type: ignore[assignment]  # noqa: E501
    conversation_guide_id: Mapped[int | None] = mapped_column(
        db.ForeignKey("conversation_guide.id")
    )
    participants: Mapped[list["ConversationParticipantPersona"]] = db.relationship(
        cascade="all, delete-orphan"
    )  # type: ignore[assignment]
    projects: Mapped[list["Project"]] = db.relationship(
        secondary="project_conversation", back_populates="conversations"
    )  # type: ignore[assignment]
    speaker_turns: Mapped[list["SpeakerTurn"]] = db.relationship(
        back_populates="conversation", cascade="all, delete-orphan"
    )  # type: ignore[assignment]

    def __repr__(self) -> str:
        return self._repr(
            id=self.id,
            cortico_id=self.cortico_id,
            project=[project.name for project in self.projects],
            guide_id=self.conversation_guide_id,
        )
