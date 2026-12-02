"""Async engine and session factory."""

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from tallerbot.db.config import DatabaseSettings


def create_engine(settings: DatabaseSettings) -> AsyncEngine:
    """Create the engine (connection pool). One per process."""
    return create_async_engine(settings.url.get_secret_value())


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Create the session factory. Each operation opens its own session.

    expire_on_commit=False: otherwise reading an attribute after commit() would
    trigger a hidden query, which fails in async code.
    """
    return async_sessionmaker(engine, expire_on_commit=False)
