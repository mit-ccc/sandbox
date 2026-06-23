"""Data model for a conversion voice."""

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, validates

from app.models.core import HEX_COLOR_PATTERN, Base, db
from app.models.tag import Tag


class ConversionVoice(Base):
    """Represents an implementation of a voice model to convert audio."""

    color: Mapped[str] = mapped_column(String(7))
    conversion_model: Mapped[str] = mapped_column(String(70))
    conversion_model_identifier: Mapped[str] = mapped_column(String(70), unique=True)
    name: Mapped[str] = mapped_column(String(90))

    # Relationships
    meronymity_tags: Mapped[list["Tag"]] = db.relationship(
        secondary="conversion_voice_tag"
    )  # type: ignore[assignment]

    @validates("color")
    def validate_color(self, key: str, color: str) -> str:
        if not HEX_COLOR_PATTERN.match(color):
            raise ValueError(
                f"Invalid color hex code: {color}. Must be in the format "
                "#RRGGBB or #RGB."
            )
        return color

    @validates("meronymity_tags")
    def validate_meronymity_tags(self, key: str, tag: Tag) -> Tag:
        if tag.type.value != "identity":
            raise ValueError(
                "Tag must be 'identity' if setting as conversion voice meronymity tag."
            )
        return tag

    def __repr__(self) -> str:
        return self._repr(
            id=self.id,
            conversion_model=self.conversion_model_identifier,
            tags=self.meronymity_tags,
        )
