"""Data model for a persona."""

from typing import TYPE_CHECKING, Optional

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, validates

from app.models.core import HEX_COLOR_PATTERN, Base, db

if TYPE_CHECKING:
    from app.models.account import Account
    from app.models.conversion_voice import ConversionVoice
    from app.models.media import Media
    from app.models.tag import Tag


class Persona(Base):
    """Represents an account persona. Accounts may have multiple personas."""

    name: Mapped[str] = mapped_column(String(90))
    voice_color: Mapped[str] = mapped_column(String(7), default="#808080")

    # Relationships
    account_id: Mapped[int] = mapped_column(db.ForeignKey("account.id"))
    account: Mapped["Account"] = db.relationship(foreign_keys=[account_id])  # type: ignore[assignment]  # noqa: E501
    avatar_image_id: Mapped[int | None] = mapped_column(db.ForeignKey("media.id"))
    avatar_image: Mapped[Optional["Media"]] = db.relationship()  # type: ignore[assignment]  # noqa: E501
    conversion_voice_id: Mapped[int | None] = mapped_column(
        db.ForeignKey("conversion_voice.id")
    )
    conversion_voice: Mapped[Optional["ConversionVoice"]] = db.relationship()  # type: ignore[assignment]  # noqa: E501
    meronymity_tags: Mapped[list["Tag"]] = db.relationship(secondary="persona_tag")  # type: ignore[assignment]  # noqa: E501
    parent_persona_id: Mapped[int | None] = mapped_column(db.ForeignKey("persona.id"))
    parent_persona: Mapped[Optional["Persona"]] = db.relationship(
        foreign_keys=[parent_persona_id], remote_side="Persona.id"
    )  # type: ignore[assignment]

    @validates("voice_color")
    def validate_voice_color(self, key: str, color: str) -> str:
        if not HEX_COLOR_PATTERN.match(color):
            raise ValueError(
                f"Invalid color hex code: {color}. Must be in the format "
                "#RRGGBB or #RGB."
            )
        return color

    def __repr__(self) -> str:
        return self._repr(
            id=self.id,
            name=self.name,
            account=self.account,
            tags=self.meronymity_tags,
            parent=self.parent_persona,
            voice=self.conversion_voice,
        )
