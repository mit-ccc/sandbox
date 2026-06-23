"""Data model for an email capture."""

from datetime import datetime

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.core import Base, db
from app.models.tool import Tool


class EmailCapture(Base):
    """Represents a captured email."""

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    # Relationships
    additional_tools: Mapped[list["Tool"]] = db.relationship(
        secondary="email_capture_additional_tool"
    )  # type: ignore[assignment]
    entry_tool: Mapped[Tool] = db.relationship()  # type: ignore[assignment]
    entry_tool_id: Mapped[int] = mapped_column(db.ForeignKey("tool.id"))

    def __repr__(self) -> str:
        return self._repr(
            id=self.id,
            email=self.email,
            entry_tool=self.entry_tool.name,
            additional_tools=[tool.name for tool in self.additional_tools],
        )
