"""Synchronous SQLAlchemy session helper for Celery worker tasks."""

from collections.abc import Generator
from contextlib import contextmanager

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

_sync_engine: Engine | None = None
_sync_factory: sessionmaker[Session] | None = None


def get_sync_session_factory() -> sessionmaker[Session]:
    """Lazily initialize sync SQLAlchemy engine using psycopg v3."""
    global _sync_engine, _sync_factory  # noqa: PLW0603
    if _sync_factory is None:
        cfg = get_settings()
        _sync_engine = create_engine(cfg.DATABASE_URL, pool_pre_ping=True)
        _sync_factory = sessionmaker(bind=_sync_engine, expire_on_commit=False)
    return _sync_factory


@contextmanager
def get_sync_session() -> Generator[Session]:
    """Context manager yielding a synchronous SQLAlchemy Session."""
    factory = get_sync_session_factory()
    with factory() as session:
        yield session
