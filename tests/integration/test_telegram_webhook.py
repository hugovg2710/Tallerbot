"""The webhook end to end, with PostgreSQL and a fake Bot API: one answer per update."""

import asyncio
from collections.abc import AsyncIterator

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from telegram_support import FAKE_SECRET, FAKE_TOKEN, FakeTelegram, update_json

from tallerbot.api import app as app_module
from tallerbot.api.telegram import SECRET_HEADER
from tallerbot.config import TELEGRAM_BOT_TOKEN, TELEGRAM_WEBHOOK_SECRET
from tallerbot.db.config import DATABASE_URL, DatabaseSettings
from tallerbot.db.models import InboundEvent

URL = "/telegram/webhook"
HEADERS = {SECRET_HEADER: FAKE_SECRET}
UPDATE = update_json("private_text")


@pytest.fixture
def telegram() -> FakeTelegram:
    return FakeTelegram()


@pytest.fixture
async def api(monkeypatch: pytest.MonkeyPatch, committed_settings: DatabaseSettings, committed_sessions: async_sessionmaker[AsyncSession], telegram: FakeTelegram) -> AsyncIterator[httpx.AsyncClient]:
    """The application on the committed database (inbound_events already empty) and the fake Bot API."""
    monkeypatch.setenv(DATABASE_URL, committed_settings.url.get_secret_value())
    monkeypatch.setenv(TELEGRAM_BOT_TOKEN, FAKE_TOKEN)
    monkeypatch.setenv(TELEGRAM_WEBHOOK_SECRET, FAKE_SECRET)
    monkeypatch.setattr(app_module, "create_http_client", telegram.http)
    app = app_module.create_app()
    async with app.router.lifespan_context(app), httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        yield client


async def test_the_echo_answers_through_the_webhook(api: httpx.AsyncClient, telegram: FakeTelegram) -> None:
    response = await api.post(URL, json=UPDATE, headers=HEADERS)

    assert response.status_code == 200
    (sent,) = telegram.sent()
    assert sent.payload["text"] == "Recibido: hola"


async def test_the_same_update_twice_gets_one_answer(api: httpx.AsyncClient, telegram: FakeTelegram) -> None:
    first = await api.post(URL, json=UPDATE, headers=HEADERS)
    second = await api.post(URL, json=UPDATE, headers=HEADERS)

    assert (first.status_code, second.status_code) == (200, 200)
    assert len(telegram.sent()) == 1


async def test_ten_deliveries_at_once_get_exactly_one_answer(api: httpx.AsyncClient, telegram: FakeTelegram) -> None:
    responses = await asyncio.gather(*(api.post(URL, json=UPDATE, headers=HEADERS) for _ in range(10)))

    assert [response.status_code for response in responses] == [200] * 10
    assert len(telegram.sent()) == 1


async def test_a_rejected_request_registers_nothing(api: httpx.AsyncClient, committed_sessions: async_sessionmaker[AsyncSession]) -> None:
    assert (await api.post(URL, json=UPDATE)).status_code == 401

    async with committed_sessions() as session:
        assert await session.scalar(select(InboundEvent)) is None


async def test_a_failure_answering_still_gives_200_and_leaves_the_event_failed(api: httpx.AsyncClient, telegram: FakeTelegram, committed_sessions: async_sessionmaker[AsyncSession]) -> None:
    telegram.answer("sendMessage", httpx.Response(403, json={"ok": False, "error_code": 403, "description": "Forbidden: bot was blocked by the user"}))

    response = await api.post(URL, json=UPDATE, headers=HEADERS)

    assert response.status_code == 200
    async with committed_sessions() as session:
        row = await session.scalar(select(InboundEvent))
    assert row is not None
    assert (row.status, row.error) == ("failed", "TelegramError")
