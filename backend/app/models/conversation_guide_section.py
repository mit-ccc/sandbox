"""Data model for a conversation guide section."""

from typing import TYPE_CHECKING, Optional

from sqlalchemy import Enum, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.core import Base, db
from app.models.enums import ConvoGuideSectionCategory, ConvoGuideSectionPromptType

if TYPE_CHECKING:
    from app.models.conversation_guide import ConversationGuide
    from app.models.media import Media
    from app.models.tag import Tag


class ConversationGuideSection(Base):
    """Represents a section of a conversation guide."""

    category: Mapped[ConvoGuideSectionCategory] = mapped_column(
        Enum(ConvoGuideSectionCategory)
    )
    description: Mapped[str] = mapped_column(String(200))
    estimated_time_mins: Mapped[int] = mapped_column(Integer)
    instructions: Mapped[str | None] = mapped_column(String)
    objective: Mapped[str] = mapped_column(String(200))
    order_index: Mapped[int] = mapped_column(Integer)
    prompt: Mapped[str] = mapped_column(String)
    prompt_type: Mapped[ConvoGuideSectionPromptType] = mapped_column(
        Enum(ConvoGuideSectionPromptType)
    )
    title: Mapped[str] = mapped_column(String(250))

    # Relationships
    conversation_guide: Mapped["ConversationGuide"] = db.relationship(
        back_populates="sections"
    )  # type: ignore[assignment]
    conversation_guide_id: Mapped[int] = mapped_column(
        db.ForeignKey("conversation_guide.id")
    )
    media: Mapped[list["Media"]] = db.relationship(secondary="guide_section_media")  # type: ignore[assignment]
    parent_prompt: Mapped[Optional["ConversationGuideSection"]] = db.relationship(
        backref="child_prompts", remote_side="ConversationGuideSection.id"
    )  # type: ignore[assignment]
    parent_prompt_id: Mapped[int | None] = mapped_column(
        db.ForeignKey("conversation_guide_section.id")
    )
    structural_tag: Mapped[Optional["Tag"]] = db.relationship()  # type: ignore[assignment]  # noqa: E501
    structural_tag_id: Mapped[int | None] = mapped_column(db.ForeignKey("tag.id"))

    def __repr__(self) -> str:
        return self._repr(
            id=self.id,
            guide_id=self.conversation_guide_id,
            title=self.title,
            objective=self.objective,
            type=self.prompt_type,
            category=self.category,
            estimated_mins=self.estimated_time_mins,
        )
