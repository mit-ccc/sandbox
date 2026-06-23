"""Data model for a conversation metric."""

from typing import TYPE_CHECKING

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.core import Base, db

if TYPE_CHECKING:
    from app.models.account import Account
    from app.models.conversation import Conversation


class ConversationMetric(Base):
    """Represents a metric analyzing a conversation."""

    calculation: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(String(200))
    name: Mapped[str] = mapped_column(String(90))
    notes: Mapped[str | None] = mapped_column(String)
    value: Mapped[str] = mapped_column(String(90))

    # Relationships
    conversation: Mapped["Conversation"] = db.relationship()  # type: ignore[assignment]
    conversation_id: Mapped[int] = mapped_column(db.ForeignKey("conversation.id"))
    creator_account: Mapped["Account"] = db.relationship()  # type: ignore[assignment]
    creator_account_id: Mapped[int] = mapped_column(db.ForeignKey("account.id"))

    def __repr__(self) -> str:
        return self._repr(
            id=self.id, name=self.name, value=self.value, convo=self.conversation
        )
