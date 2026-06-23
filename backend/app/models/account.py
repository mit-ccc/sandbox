"""Data model for a user account."""

from collections.abc import Sequence
from datetime import datetime
from typing import TYPE_CHECKING, Any, Optional
from uuid import uuid4

from flask_security import UserMixin
from sqlalchemy import JSON, Boolean, ColumnElement, DateTime, Integer, String
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import Mapped, mapped_column

from app.models.core import Base, db

if TYPE_CHECKING:
    from app.models.persona import Persona
    from app.models.project import Project
    from app.models.role import Role


class Account(Base, UserMixin):
    """
    Represents a user account in CCC's system.
    Users log in with their Cortico credentials.
    If they have a Cortico account ID, the system will save it as well.
    """

    active: Mapped[bool] = mapped_column(Boolean, default=True)
    cortico_id: Mapped[int | None] = mapped_column(Integer)
    demographics: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    first_name: Mapped[str | None] = mapped_column(String)
    last_name: Mapped[str | None] = mapped_column(String)
    password: Mapped[str | None] = mapped_column(String, nullable=True)
    settings: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)

    # Tracking fields for Flask-Security
    confirmed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    current_login_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    current_login_ip: Mapped[str | None] = mapped_column(String(100))
    fs_uniquifier: Mapped[str] = mapped_column(
        String, unique=True, nullable=False, default=lambda: str(uuid4())
    )
    last_login_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    last_login_ip: Mapped[str | None] = mapped_column(String(100))
    login_count: Mapped[int] = mapped_column(Integer, default=0)

    # Relationships
    default_persona_id: Mapped[int | None] = mapped_column(
        db.ForeignKey("persona.id", use_alter=True)
    )
    default_persona: Mapped[Optional["Persona"]] = db.relationship(
        foreign_keys=[default_persona_id]
    )  # type: ignore[assignment]
    projects: Mapped[list["Project"]] = db.relationship(
        secondary="account_project", back_populates="accounts"
    )  # type: ignore[assignment]
    roles: Mapped[Sequence["Role"]] = db.relationship(
        secondary="account_role", back_populates="accounts", collection_class=list
    )  # type: ignore[assignment]

    @hybrid_property
    def name(self) -> str | None:
        return f"{self.first_name} {self.last_name}"

    @name.inplace.expression
    @classmethod
    def _name_expression(cls) -> ColumnElement[str | None]:
        return cls.first_name + " " + cls.last_name

    def __repr__(self) -> str:
        return self._repr(
            id=self.id,
            email=self.email,
            last_login=self.last_login_at,
            roles=self.roles,
        )
