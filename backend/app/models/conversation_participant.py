"""Data model for a conversation participant."""

from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, Boolean
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.schema import UniqueConstraint

from app.models.core import Base, db

if TYPE_CHECKING:
    from app.models.conversation import Conversation
    from app.models.persona import Persona


class ConversationParticipantPersona(Base):
    """
    Represents a participant in a conversation.
    Includes facilitators. Saves snapshot of persona demographics.
    """

    demographics: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    facilitator: Mapped[bool] = mapped_column(Boolean, default=False)

    # Relationships
    conversation: Mapped["Conversation"] = db.relationship(
        back_populates="participants"
    )  # type: ignore[assignment]
    conversation_id: Mapped[int] = mapped_column(db.ForeignKey("conversation.id"))
    participant_persona: Mapped["Persona"] = db.relationship()  # type: ignore[assignment]  # noqa: E501
    participant_persona_id: Mapped[int] = mapped_column(db.ForeignKey("persona.id"))

    UniqueConstraint(
        "conversation_id", "participant_persona_id", name="convo_participant_uc"
    )

    def __repr__(self) -> str:
        return self._repr(
            convo=self.conversation,
            persona=self.participant_persona,
            facilitator=self.facilitator,
        )
