"""Data model for a permission."""

from sqlalchemy import Enum, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.core import Base
from app.models.enums import PermissionOperation


class Permission(Base):
    """Represents a permission on a resource."""

    operation: Mapped[PermissionOperation] = mapped_column(Enum(PermissionOperation))
    resource: Mapped[str] = mapped_column(String(90))
    resource_cortico_id: Mapped[int] = mapped_column(Integer)

    def __repr__(self) -> str:
        return self._repr(
            operation=self.operation,
            resource=f"{self.resource} {self.resource_cortico_id}",
        )
