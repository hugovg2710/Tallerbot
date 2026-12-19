"""POST /telegram/webhook without a database: secret, token, answers and logs."""

import hmac
import logging
from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from telegram_support import FAKE_SECRET, FAKE_TOKEN, FakeTelegram, update_json

from tallerbot.api import app as app_module
from tallerbot.api import telegram as webhook_module
from tallerbot.api.telegram import SECRET_HEADER
from tallerbot.config import TELEGRAM_BOT_TOKEN, TELEGRAM_WEBHOOK_SECRET
from tallerbot.db.config import DATABASE_URL
from tallerbot.services.inbound import EventNotRegisteredError

URL = "/telegram/webhook"
UPDATE = update_json("private_text")


class FakeDispatch:
    """Stands in for dispatch: records the updates and the channel, or raises."""

    def __init__(self) -> None:
        self.updates: list[int] = []
        self.channels: list[Any] = []
        self.error: Exception | None = None

    async def __call__(self, update: Any, *, channel: Any, **_: Any) -> bool:
        self.updates.append(update.update_id)
        self.channels.append(channel)
        if self.error is not None:
            raise self.error
        return True


@pytest.fixture
def telegram() -> FakeTelegram:
    return FakeTelegram()


@pytest.fixture(autouse=True)
def environment(monkeypatch: pytest.MonkeyPatch, telegram: FakeTelegram) -> None:
    """A database nobody listens to, fake Telegram values and a fake Bot API."""
    monkeypatch.setenv(DATABASE_URL, "postgresql+psycopg://user:password@127.0.0.1:1/tallerbot")
    monkeypatch.setenv(TELEGRAM_BOT_TOKEN, FAKE_TOKEN)
    monkeypatch.setenv(TELEGRAM_WEBHOOK_SECRET, FAKE_SECRET)
    monkeypatch.setattr(app_module, "create_http_client", telegram.http)


@pytest.fixture
def fake_dispatch(monkeypatch: pytest.MonkeyPatch) -> FakeDispatch:
    fake = FakeDispatch()
    monkeypatch.setattr(webhook_module, "dispatch", fake)
    return fake


@pytest.fixture
def logs(caplog: pytest.LogCaptureFixture) -> pytest.LogCaptureFixture:
    caplog.set_level(logging.INFO)
    return caplog


async def started(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    async with app.router.lifespan_context(app), httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        yield client


@pytest.fixture
async def api() -> AsyncIterator[httpx.AsyncClient]:
    async for client in started(app_module.create_app()):
        yield client


# --- Webhook autenticado ----------------------------------------------------------


async def test_without_the_header_answers_401(api: httpx.AsyncClient, fake_dispatch: FakeDispatch) -> None:
    response = await api.post(URL, json=UPDATE)

    assert response.status_code == 401
    assert fake_dispatch.updates == []


async def test_with_a_wrong_secret_answers_401(api: httpx.AsyncClient, fake_dispatch: FakeDispatch) -> None:
    response = await api.post(URL, json=UPDATE, headers={SECRET_HEADER: "otro-secreto"})

    assert response.status_code == 401
    assert fake_dispatch.updates == []


async def test_a_request_without_the_secret_gets_401_whatever_its_body(api: httpx.AsyncClient, fake_dispatch: FakeDispatch) -> None:
    response = await api.post(URL, content=b"esto no es json")

    assert response.status_code == 401


@pytest.mark.parametrize("unset", [[TELEGRAM_WEBHOOK_SECRET], [TELEGRAM_WEBHOOK_SECRET, TELEGRAM_BOT_TOKEN]])
async def test_without_a_configured_secret_answers_401_to_any_header(monkeypatch: pytest.MonkeyPatch, fake_dispatch: FakeDispatch, unset: list[str]) -> None:
    for name in unset:
        monkeypatch.delenv(name)

    async for api in started(app_module.create_app()):
        for headers in ({}, {SECRET_HEADER: ""}, {SECRET_HEADER: FAKE_SECRET}):
            assert (await api.post(URL, json=UPDATE, headers=headers)).status_code == 401

    assert fake_dispatch.updates == []


async def test_with_the_right_secret_answers_200_and_processes_the_update(api: httpx.AsyncClient, fake_dispatch: FakeDispatch) -> None:
    response = await api.post(URL, json=UPDATE, headers={SECRET_HEADER: FAKE_SECRET})

    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert fake_dispatch.updates == [UPDATE["update_id"]]


async def test_the_secret_is_compared_in_constant_time(monkeypatch: pytest.MonkeyPatch, api: httpx.AsyncClient, fake_dispatch: FakeDispatch) -> None:
    compared: list[tuple[bytes, bytes]] = []
    real = hmac.compare_digest

    def spy(a: bytes, b: bytes) -> bool:
        compared.append((a, b))
        return real(a, b)

    monkeypatch.setattr(hmac, "compare_digest", spy)

    assert (await api.post(URL, json=UPDATE, headers={SECRET_HEADER: "otro-secreto"})).status_code == 401
    assert (await api.post(URL, json=UPDATE, headers={SECRET_HEADER: FAKE_SECRET})).status_code == 200
    assert compared == [(b"otro-secreto", FAKE_SECRET.encode()), (FAKE_SECRET.encode(), FAKE_SECRET.encode())]


async def test_an_invalid_body_with_the_secret_answers_422_without_echoing_it(api: httpx.AsyncClient, fake_dispatch: FakeDispatch) -> None:
    response = await api.post(URL, json={"message": {"text": "mi matrícula 1234BCD"}}, headers={SECRET_HEADER: FAKE_SECRET})

    assert response.status_code == 422
    assert "1234BCD" not in response.text
    assert fake_dispatch.updates == []


# --- Webhook sin token configurado ----------------------------------------------------


async def test_without_token_answers_503_and_names_the_variable(monkeypatch: pytest.MonkeyPatch, fake_dispatch: FakeDispatch, logs: pytest.LogCaptureFixture) -> None:
    monkeypatch.delenv(TELEGRAM_BOT_TOKEN)

    async for api in started(app_module.create_app()):
        response = await api.post(URL, json=UPDATE, headers={SECRET_HEADER: FAKE_SECRET})

    assert response.status_code == 503
    assert fake_dispatch.updates == []
    assert TELEGRAM_BOT_TOKEN in logs.text


# --- Webhook que responde aunque el proceso falle -------------------------------------


async def test_a_failure_still_answers_200_and_is_logged_without_its_text(api: httpx.AsyncClient, fake_dispatch: FakeDispatch, logs: pytest.LogCaptureFixture) -> None:
    fake_dispatch.error = RuntimeError("la matrícula 1234ABC falló")

    response = await api.post(URL, json=UPDATE, headers={SECRET_HEADER: FAKE_SECRET})

    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert "RuntimeError" in logs.text
    assert "1234ABC" not in logs.text


async def test_an_update_that_cannot_be_registered_answers_503(api: httpx.AsyncClient, fake_dispatch: FakeDispatch) -> None:
    fake_dispatch.error = EventNotRegisteredError("no se pudo registrar")

    response = await api.post(URL, json=UPDATE, headers={SECRET_HEADER: FAKE_SECRET})

    assert response.status_code == 503


# --- Base de datos no disponible al recibir un update ----------------------------------


async def test_with_the_database_down_answers_503_and_does_not_process(api: httpx.AsyncClient, telegram: FakeTelegram) -> None:
    response = await api.post(URL, json=UPDATE, headers={SECRET_HEADER: FAKE_SECRET})

    assert response.status_code == 503
    assert telegram.calls == []


# --- Cliente de Telegram compartido en la API ------------------------------------------


async def test_one_telegram_client_for_every_request_and_closed_on_stop(monkeypatch: pytest.MonkeyPatch, telegram: FakeTelegram, fake_dispatch: FakeDispatch) -> None:
    created: list[httpx.AsyncClient] = []

    def spy() -> httpx.AsyncClient:
        created.append(telegram.http())
        return created[-1]

    monkeypatch.setattr(app_module, "create_http_client", spy)

    async for api in started(app_module.create_app()):
        for _ in range(3):
            assert (await api.post(URL, json=UPDATE, headers={SECRET_HEADER: FAKE_SECRET})).status_code == 200
        assert not created[0].is_closed

    assert len(created) == 1
    assert created[0].is_closed
    assert len(fake_dispatch.channels) == 3
    assert fake_dispatch.channels[0] is fake_dispatch.channels[1] is fake_dispatch.channels[2]


async def test_without_token_no_telegram_client_is_created(monkeypatch: pytest.MonkeyPatch) -> None:
    created: list[object] = []
    monkeypatch.setattr(app_module, "create_http_client", lambda: created.append(object()))
    monkeypatch.delenv(TELEGRAM_BOT_TOKEN)

    async for api in started(app_module.create_app()):
        assert (await api.get("/docs")).status_code == 200

    assert created == []
