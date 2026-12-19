"""The FastAPI application and what it opens and closes with it."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from tallerbot.api import health, telegram
from tallerbot.channels.telegram.client import TelegramClient, create_http_client, quiet_http_logs
from tallerbot.channels.telegram.gateway import TelegramGateway
from tallerbot.config import load_settings
from tallerbot.db.session import create_engine, create_session_factory
from tallerbot.services.echo import echo


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """One engine and one Telegram HTTP client for the whole life of the application.

    The settings are read here, not on import. Creating the engine does not
    connect, so the API starts even if the database is down. Without a bot
    token there is no Telegram client and the webhook answers 503.
    """
    settings = load_settings()
    quiet_http_logs()
    engine = create_engine(settings.database)
    app.state.session_factory = create_session_factory(engine)
    app.state.telegram_webhook_secret = settings.telegram_webhook_secret
    app.state.telegram_handler = echo
    app.state.telegram_gateway = None
    http = None
    try:
        if settings.telegram_bot_token is not None:
            http = create_http_client()
            app.state.telegram_gateway = TelegramGateway(TelegramClient(http, settings.telegram_bot_token))
        yield
    finally:
        if http is not None:
            await http.aclose()
        await engine.dispose()


def create_app() -> FastAPI:
    """Build a new application."""
    app = FastAPI(title="TallerBot", lifespan=lifespan)
    app.include_router(health.router)
    app.include_router(telegram.router)
    return app


app = create_app()
