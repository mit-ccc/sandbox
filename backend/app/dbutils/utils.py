"""Shared utilities for database utility functions."""

from collections.abc import Generator
from contextlib import contextmanager

from sqlalchemy.exc import SQLAlchemyError

from app.models import db


@contextmanager
def managed_commit(commit: bool = True) -> Generator[None, None, None]:
    """
    Commit the session on exit, roll back on SQLAlchemyError.

    Usage:
        with managed_commit(commit):
            db.session.add(obj)
        return obj
    """
    try:
        yield
        if commit:
            db.session.commit()
    except SQLAlchemyError:
        if commit:
            db.session.rollback()
        raise
