"""Data model for media."""

from sqlalchemy import Enum, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.core import Base
from app.models.enums import MediaType


class Media(Base):
    """Represents any type of media, uploaded to CCC's S3."""

    description: Mapped[str | None] = mapped_column(String(200))
    name: Mapped[str] = mapped_column(String(90))
    s3_link: Mapped[str] = mapped_column(String, unique=True)
    type: Mapped[MediaType] = mapped_column(Enum(MediaType))

    def __repr__(self) -> str:
        return self._repr(id=self.id, name=self.name, s3_link=self.s3_link)
