"""Async SQLAlchemy 2.0 engine and session management."""

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import Settings, get_settings


class _DatabaseState:
    engine: AsyncEngine | None = None
    session_factory: async_sessionmaker[AsyncSession] | None = None


_state = _DatabaseState()


def init_engine(settings: Settings | None = None) -> AsyncEngine:
    """Initialize global async SQLAlchemy engine and session factory."""
    cfg = settings or get_settings()
    engine_kwargs: dict[str, object] = {
        "echo": cfg.DATABASE_ECHO,
        "pool_pre_ping": True,
    }
    if not cfg.DATABASE_URL.startswith("sqlite"):
        engine_kwargs["pool_size"] = cfg.DATABASE_POOL_SIZE
        engine_kwargs["max_overflow"] = cfg.DATABASE_MAX_OVERFLOW

    engine = create_async_engine(cfg.DATABASE_URL, **engine_kwargs)
    _state.engine = engine
    _state.session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    return engine


def get_engine() -> AsyncEngine:
    """Return initialized AsyncEngine, creating it lazily if needed."""
    if _state.engine is None:
        return init_engine()
    return _state.engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Return initialized async_sessionmaker."""
    if _state.session_factory is None:
        init_engine()
    if _state.session_factory is None:
        raise RuntimeError("Database session factory failed to initialize.")
    return _state.session_factory


async def dispose_engine() -> None:
    """Dispose global engine connections cleanly on shutdown."""
    if _state.engine is not None:
        await _state.engine.dispose()
        _state.engine = None
        _state.session_factory = None


async def get_db_session() -> AsyncGenerator[AsyncSession]:
    """Yield an AsyncSession per request with automatic cleanup."""
    factory = get_session_factory()
    async with factory() as session:
        yield session
