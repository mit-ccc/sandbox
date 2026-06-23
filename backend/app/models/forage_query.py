"""Data model for a logged Forage query."""

from datetime import datetime
from typing import Optional

from sqlalchemy import JSON, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.account import Account
from app.models.core import Base, db
from app.models.project import Project


class ForageQuery(Base):
    """Logs one user-initiated Forage search (and optional analysis)."""

    # User settings
    query: Mapped[str] = mapped_column(String)
    objective: Mapped[str | None] = mapped_column(String(64), nullable=True)
    date_range: Mapped[list | None] = mapped_column(JSON, nullable=True)
    input_scope: Mapped[str | None] = mapped_column(String(64), nullable=True)

    # Search results
    result_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    search_duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    search_task_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    search_results: Mapped[list | None] = mapped_column(JSON, nullable=True)

    # Analysis results (null if no analysis ran)
    model: Mapped[str | None] = mapped_column(String(64), nullable=True)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    completion_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    analysis_duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    analysis_task_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    analysis_results: Mapped[str | None] = mapped_column(String, nullable=True)

    # Errors encountered during search or analysis
    error: Mapped[str | None] = mapped_column(String, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    user_id: Mapped[int | None] = mapped_column(
        db.ForeignKey("account.id"), nullable=True
    )
    user: Mapped[Optional["Account"]] = db.relationship()  # type: ignore[assignment]
    corpora: Mapped[list["Project"]] = db.relationship(  # type: ignore[assignment]
        secondary="forage_query_corpus"
    )
