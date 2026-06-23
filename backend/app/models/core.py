"""Core database model class and constants."""

import re
from typing import Any

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import Integer
from sqlalchemy.orm import DeclarativeBase, Mapped, declared_attr, mapped_column

# Regex for color hex code validation (#RGB or #RRGGBB format)
HEX_COLOR_PATTERN = re.compile(r"^#([0-9a-fA-F]{3}){1,2}$")


class Base(DeclarativeBase):
    """Declarative base class with auto-generated table name and ID field."""

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    @declared_attr.directive
    def __tablename__(cls) -> str:
        """Generate table name automatically from class name."""
        import re

        name = re.sub("(.)([A-Z][a-z]+)", r"\1_\2", cls.__name__)
        return re.sub("([a-z0-9])([A-Z])", r"\1_\2", name).lower()

    def to_dict(self) -> dict[str, Any]:
        """
        Converts a SQLAlchemy ORM model instance to a dictionary.
        """
        return {
            column.name: getattr(self, column.name) for column in self.__table__.columns
        }

    def __repr__(self) -> str:
        return self._repr(id=self.id)

    def _repr(self, **fields: Any) -> str:
        """
        Formats string representation.
        From stack overflow:
        https://stackoverflow.com/questions/55713664/sqlalchemy-best-way-to-define-repr-for-large-tables
        """
        field_strings = []
        at_least_one_attached_attribute = False
        for key, field in fields.items():
            try:
                field_strings.append(f"{key}={field!r}")
            except Exception as e:
                field_strings.append(f"{key}={e}")
            finally:
                at_least_one_attached_attribute = True
        if at_least_one_attached_attribute:
            return f"<{self.__class__.__name__}({','.join(field_strings)})>"
        return f"<{self.__class__.__name__} {id(self)}>"


# Initiate database
db = SQLAlchemy(model_class=Base)
