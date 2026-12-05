"""The FastAPI application and what it opens and closes with it."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from tallerbot.api import health
from tallerbot.config import load_settings
from tallerbot.db.session import create_engine, create_session_factory


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """One engine for the whole life of the application.

    The settings are read here, not on import. Creating the engine does not
    connect, so the API starts even if the database is down.
    """
    settings = load_settings()
    engine = create_engine(settings.database)
    app.state.session_factory = create_session_factory(engine)
    try:
        yield
    finally:
        await engine.dispose()


def create_app() -> FastAPI:
    """Build a new application."""
    app = FastAPI(title="TallerBot", lifespan=lifespan)
    app.include_router(health.router)
    return app


app = create_app()
