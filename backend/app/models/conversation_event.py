"""Data model for a conversation event."""

from typing import TYPE_CHECKING

from sqlalchemy import Enum, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.core import Base, db
from app.models.enums import ConvoEventType

if TYPE_CHECKING:
    from app.models.conversation import Conversation
    from app.models.persona import Persona


class ConversationEvent(Base):
    """
    Represents a event during a conversation.
    This could be an ooo button press or the facilitator moving on to a new section.
    """

    ms_from_convo_start: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String(90))
    type: Mapped[ConvoEventType] = mapped_column(Enum(ConvoEventType))

    # Relationships
    actor_persona: Mapped["Persona"] = db.relationship()  # type: ignore[assignment]
    actor_persona_id: Mapped[int] = mapped_column(db.ForeignKey("persona.id"))
    conversation: Mapped["Conversation"] = db.relationship()  # type: ignore[assignment]
    conversation_id: Mapped[int] = mapped_column(db.ForeignKey("conversation.id"))

    def __repr__(self) -> str:
        return self._repr(
            id=self.id, name=self.name, type=self.type, convo_id=self.conversation_id
        )
