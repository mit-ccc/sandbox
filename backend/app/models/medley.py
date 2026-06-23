"""Data model for a medley."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column, validates

from app.models.core import Base, db

if TYPE_CHECKING:
    from app.models.account import Account
    from app.models.media import Media
    from app.models.medley_excerpt import MedleyExcerpt


class Medley(Base):
    """Represents a medley/playlist of excerpts."""

    captioning: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    description: Mapped[str | None] = mapped_column(String(200))
    notes: Mapped[str | None] = mapped_column(String)
    title: Mapped[str] = mapped_column(String(90))

    # Relationships
    additional_media: Mapped[list["Media"]] = db.relationship(secondary="medley_media")  # type: ignore[assignment]  # noqa: E501
    audio_id: Mapped[int] = mapped_column(db.ForeignKey("media.id"))
    audio: Mapped["Media"] = db.relationship(foreign_keys=[audio_id])  # type: ignore[assignment]  # noqa: E501
    cover_image_id: Mapped[int | None] = mapped_column(db.ForeignKey("media.id"))
    cover_image: Mapped[Optional["Media"]] = db.relationship(
        foreign_keys=[cover_image_id],
        cascade="all, delete-orphan",
        single_parent=True,
        uselist=False,
        lazy="joined",
    )  # type: ignore[assignment]
    creator_account: Mapped["Account"] = db.relationship()  # type: ignore[assignment]
    creator_account_id: Mapped[int] = mapped_column(db.ForeignKey("account.id"))
    excerpts: Mapped[list["MedleyExcerpt"]] = db.relationship(
        back_populates="medley", cascade="all, delete-orphan"
    )  # type: ignore[assignment]  # noqa: E501

    @validates("audio")
    def validate_audio(self, key: str, audio: "Media") -> "Media":
        if audio is not None and audio.type.value != "audio":
            raise ValueError("Invalid audio URL. Must be Media link of type audio.")
        return audio

    @validates("cover_image")
    def validate_cover_image(self, key: str, cover_image: "Media") -> "Media":
        if cover_image is not None and cover_image.type.value != "image":
            raise ValueError(
                "Invalid cover image URL. Must be Media link of type image."
            )
        return cover_image

    def __repr__(self) -> str:
        return self._repr(id=self.id, title=self.title, excerpts=self.excerpts)
