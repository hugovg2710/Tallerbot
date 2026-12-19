"""GET /health against a real PostgreSQL, running the real startup."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest
from httpx import ASGITransport, AsyncClient, Response
from sqlalchemy import make_url

from tallerbot.api.app import create_app
from tallerbot.config import TELEGRAM_BOT_TOKEN, TELEGRAM_WEBHOOK_SECRET
from tallerbot.db.config import DATABASE_URL, DatabaseSettings


@asynccontextmanager
async def running_api(monkeypatch: pytest.MonkeyPatch, url: str) -> AsyncIterator[AsyncClient]:
    """The application started with that database URL."""
    monkeypatch.setenv(DATABASE_URL, url)
    app = create_app()
    async with app.router.lifespan_context(app), AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


async def health_with(monkeypatch: pytest.MonkeyPatch, url: str) -> Response:
    async with running_api(monkeypatch, url) as client:
        return await client.get("/health")


def changed(settings: DatabaseSettings, **changes: object) -> str:
    """The test URL with some parts replaced."""
    return make_url(settings.url.get_secret_value()).set(**changes).render_as_string(hide_password=False)


async def test_database_up_answers_200(monkeypatch: pytest.MonkeyPatch, migrated_settings: DatabaseSettings) -> None:
    response = await health_with(monkeypatch, migrated_settings.url.get_secret_value())

    assert (response.status_code, response.json()) == (200, {"status": "ok"})


async def test_without_the_telegram_variables_answers_200(monkeypatch: pytest.MonkeyPatch, migrated_settings: DatabaseSettings) -> None:
    monkeypatch.delenv(TELEGRAM_BOT_TOKEN, raising=False)
    monkeypatch.delenv(TELEGRAM_WEBHOOK_SECRET, raising=False)

    response = await health_with(monkeypatch, migrated_settings.url.get_secret_value())

    assert (response.status_code, response.json()) == (200, {"status": "ok"})


async def test_database_without_migrations_answers_200(monkeypatch: pytest.MonkeyPatch, empty_database: DatabaseSettings) -> None:
    response = await health_with(monkeypatch, empty_database.url.get_secret_value())

    assert (response.status_code, response.json()) == (200, {"status": "ok"})


async def test_no_server_answers_503_unreachable(monkeypatch: pytest.MonkeyPatch, test_settings: DatabaseSettings) -> None:
    response = await health_with(monkeypatch, changed(test_settings, host="127.0.0.1", port=1))

    assert (response.status_code, response.json()) == (503, {"detail": "database unreachable"})


async def test_wrong_password_answers_503_and_logs_no_secrets(monkeypatch: pytest.MonkeyPatch, test_settings: DatabaseSettings, caplog: pytest.LogCaptureFixture) -> None:
    password = "wr0ng-s3cret-password"
    url = changed(test_settings, password=password)

    with caplog.at_level(logging.DEBUG):
        response = await health_with(monkeypatch, url)

    assert (response.status_code, response.json()) == (503, {"detail": "authentication failed"})
    assert "authentication failed" in caplog.text
    assert "password authentication failed for user" in caplog.text
    assert password not in caplog.text
    assert url not in caplog.text


async def test_missing_database_answers_503_not_found(monkeypatch: pytest.MonkeyPatch, test_settings: DatabaseSettings) -> None:
    response = await health_with(monkeypatch, changed(test_settings, database="tallerbot_test_missing"))

    assert (response.status_code, response.json()) == (503, {"detail": "database not found"})
