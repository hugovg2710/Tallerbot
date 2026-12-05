"""Async engine and session factory."""

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from tallerbot.db.config import DatabaseSettings


def create_engine(settings: DatabaseSettings) -> AsyncEngine:
    """Create the engine (connection pool). One per process.

    pool_pre_ping=True: a pooled connection is checked before use, so the first
    request after a database restart does not fail on a dead one.
    """
    return create_async_engine(settings.url.get_secret_value(), pool_pre_ping=True)


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Create the session factory. Each operation opens its own session.

    expire_on_commit=False: otherwise reading an attribute after commit() would
    trigger a hidden query, which fails in async code.
    """
    return async_sessionmaker(engine, expire_on_commit=False)
