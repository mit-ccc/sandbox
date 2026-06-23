"""Data model for a tool."""

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.core import Base


class Tool(Base):
    """
    Represents a tool in the CCC Sandbox.
    Includes partner-ready tools and tools still in development.
    """

    description: Mapped[str | None] = mapped_column(String(200))
    name: Mapped[str] = mapped_column(String(90), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(70))

    def __repr__(self) -> str:
        return self._repr(id=self.id, name=self.name, status=self.status)
