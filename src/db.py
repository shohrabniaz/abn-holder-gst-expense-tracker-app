"""Database engine and session helpers."""
from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from sqlmodel import Session, SQLModel, create_engine

from .config import get_settings

_engine = None


def get_engine():
    global _engine
    if _engine is None:
        settings = get_settings()
        url = settings.database_url
        connect_args = {}
        if url.startswith("sqlite"):
            connect_args = {"check_same_thread": False}
            # Ensure the parent directory exists for file-backed SQLite.
            prefix = "sqlite:///"
            if url.startswith(prefix):
                db_path = Path(url[len(prefix):])
                if str(db_path) not in (":memory:", ""):
                    db_path.parent.mkdir(parents=True, exist_ok=True)
        _engine = create_engine(url, echo=False, connect_args=connect_args)
    return _engine


def reset_engine() -> None:
    """Drop the cached engine (used by tests that swap the database URL)."""
    global _engine
    if _engine is not None:
        _engine.dispose()
    _engine = None


def init_db() -> None:
    # Import models so their tables are registered on the metadata.
    from . import models  # noqa: F401

    SQLModel.metadata.create_all(get_engine())


def get_session() -> Iterator[Session]:
    with Session(get_engine()) as session:
        yield session
