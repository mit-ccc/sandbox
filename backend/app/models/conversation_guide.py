"""Data model for a conversation guide."""

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Enum, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.core import Base, db
from app.models.enums import ConvoGuideStatus, ConvoGuideType, Visibility

if TYPE_CHECKING:
    from app.models.account import Account
    from app.models.conversation_guide_section import ConversationGuideSection
    from app.models.media import Media
    from app.models.project import Project


class ConversationGuide(Base):
    """
    Represents the container of a conversation guide.
    The "meat" of a guide will be in the sections.
    """

    ai_assisted_generation: Mapped[bool] = mapped_column(Boolean, default=False)
    description: Mapped[str] = mapped_column(String(200))
    facilitated: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[ConvoGuideStatus] = mapped_column(Enum(ConvoGuideStatus))
    title: Mapped[str] = mapped_column(String(90))
    type: Mapped[ConvoGuideType] = mapped_column(Enum(ConvoGuideType))
    visibility: Mapped[Visibility] = mapped_column(Enum(Visibility))

    # Relationships
    creator_account: Mapped["Account"] = db.relationship()  # type: ignore[assignment]
    creator_account_id: Mapped[int] = mapped_column(db.ForeignKey("account.id"))
    media: Mapped[list["Media"]] = db.relationship(secondary="guide_media")  # type: ignore[assignment]  # noqa: E501
    project: Mapped["Project"] = db.relationship()  # type: ignore[assignment]
    project_id: Mapped[int] = mapped_column(db.ForeignKey("project.id"))
    sections: Mapped[list["ConversationGuideSection"]] = db.relationship(
        back_populates="conversation_guide", cascade="all, delete-orphan"
    )  # type: ignore[assignment]

    def __repr__(self) -> str:
        return self._repr(
            id=self.id,
            title=self.title,
            type=self.type,
            status=self.status,
        )
