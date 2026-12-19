"""Long polling with a fake Bot API: order, offset, isolated failures and stops."""

import logging
from collections.abc import AsyncIterator
from functools import partial

import httpx
import pytest
from pydantic import SecretStr
from telegram_support import FAKE_TOKEN, FakeChannel, FakeTelegram, StopPollingError, failure, ok, text_update

from tallerbot.channels.telegram.client import TelegramClient
from tallerbot.channels.telegram.dispatch import dispatch
from tallerbot.channels.telegram.models import TgUpdate
from tallerbot.channels.telegram.polling import RETRY_DELAY_SECONDS, PollingStoppedError, main, poll_once, run_polling
from tallerbot.config import TELEGRAM_BOT_TOKEN
from tallerbot.db.config import DATABASE_URL, DatabaseSettings
from tallerbot.db.session import create_engine, create_session_factory
from tallerbot.services.echo import echo
from tallerbot.services.inbound import EventNotRegisteredError

# Nothing listens on port 1: connecting fails at once, as with a database that is down.
DOWN_DATABASE = "postgresql+psycopg://user:password@127.0.0.1:1/tallerbot"


class Recorder:
    """A process function that records the updates and fails on the ids it is told to."""

    def __init__(self, failing: dict[int, Exception] | None = None) -> None:
        self.seen: list[int] = []
        self.failing = failing or {}

    async def __call__(self, update: TgUpdate) -> None:
        self.seen.append(update.update_id)
        if update.update_id in self.failing:
            raise self.failing[update.update_id]


class Sleeps:
    """A sleep that does not wait and remembers how long it was asked to."""

    def __init__(self) -> None:
        self.calls: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.calls.append(seconds)


@pytest.fixture
def telegram() -> FakeTelegram:
    return FakeTelegram()


@pytest.fixture
async def client(telegram: FakeTelegram) -> AsyncIterator[TelegramClient]:
    async with telegram.http() as http:
        yield telegram.client(http)


@pytest.fixture
def logs(caplog: pytest.LogCaptureFixture) -> pytest.LogCaptureFixture:
    caplog.set_level(logging.INFO)
    return caplog


# --- Sondeo largo en local --------------------------------------------------------


async def test_three_updates_in_order_and_the_next_request_from_the_fourth(telegram: FakeTelegram, client: TelegramClient) -> None:
    telegram.answer("getUpdates", ok([text_update(101), text_update(102), text_update(103)]))
    process = Recorder()

    with pytest.raises(StopPollingError):
        await run_polling(client, process, sleep=Sleeps())

    assert process.seen == [101, 102, 103]
    assert telegram.methods() == ["getWebhookInfo", "getUpdates", "getUpdates"]
    assert "offset" not in telegram.calls[1].payload
    assert telegram.calls[2].payload["offset"] == 104


async def test_a_wait_without_updates_asks_again_from_the_same_place(telegram: FakeTelegram, client: TelegramClient, logs: pytest.LogCaptureFixture) -> None:
    telegram.answer("getUpdates", ok([]))
    sleeps = Sleeps()

    assert await poll_once(client, Recorder(), 50, sleep=sleeps) == 50
    assert sleeps.calls == []
    assert not [record for record in logs.records if record.levelno >= logging.WARNING]


# --- Fallo de un update aislado ---------------------------------------------------


async def test_the_second_of_three_fails_and_the_others_go_on(telegram: FakeTelegram, client: TelegramClient, logs: pytest.LogCaptureFixture) -> None:
    telegram.answer("getUpdates", ok([text_update(101), text_update(102), text_update(103)]))
    process = Recorder(failing={102: ValueError("la matrícula 1234ABC no cuadra")})

    assert await poll_once(client, process, None, sleep=Sleeps()) == 104

    assert process.seen == [101, 102, 103]
    assert "update 102 fallido" in logs.text
    assert "ValueError" in logs.text
    assert "test_polling.py" in logs.text  # the traceback, file and line
    assert "1234ABC" not in logs.text


# --- Sondeo con un webhook configurado --------------------------------------------


async def test_polling_stops_if_there_is_a_webhook_and_does_not_delete_it(telegram: FakeTelegram, client: TelegramClient) -> None:
    telegram.webhook_url = "https://tallerbot.example/telegram/webhook"

    with pytest.raises(PollingStoppedError, match="webhook"):
        await run_polling(client, Recorder(), sleep=Sleeps())

    assert telegram.methods() == ["getWebhookInfo"]


# --- Errores al pedir updates en el sondeo -----------------------------------------


@pytest.mark.parametrize("answer", [httpx.ConnectError("sin red"), httpx.ReadTimeout("lento"), failure(502, "Bad Gateway"), failure(429, "Too Many Requests: retry after 3")])
async def test_a_temporary_error_waits_and_asks_again_from_the_same_place(telegram: FakeTelegram, client: TelegramClient, logs: pytest.LogCaptureFixture, answer: httpx.Response | Exception) -> None:
    telegram.answer("getUpdates", answer)
    sleeps = Sleeps()

    assert await poll_once(client, Recorder(), 77, sleep=sleeps) == 77

    assert sleeps.calls == [RETRY_DELAY_SECONDS]
    assert "no se pudieron pedir los updates" in logs.text
    assert FAKE_TOKEN not in logs.text


async def test_an_invalid_token_stops_polling_without_showing_it(telegram: FakeTelegram, client: TelegramClient) -> None:
    telegram.answer("getUpdates", failure(401, "Unauthorized"))

    with pytest.raises(PollingStoppedError, match=TELEGRAM_BOT_TOKEN) as caught:
        await poll_once(client, Recorder(), None, sleep=Sleeps())

    assert FAKE_TOKEN not in str(caught.value)


async def test_an_invalid_token_also_stops_at_the_webhook_check(telegram: FakeTelegram, client: TelegramClient) -> None:
    telegram.answer("getWebhookInfo", failure(401, "Unauthorized"))

    with pytest.raises(PollingStoppedError, match=TELEGRAM_BOT_TOKEN):
        await run_polling(client, Recorder(), sleep=Sleeps())


async def test_a_conflict_stops_polling(telegram: FakeTelegram, client: TelegramClient) -> None:
    telegram.answer("getUpdates", failure(409, "Conflict: terminated by other getUpdates request"))

    with pytest.raises(PollingStoppedError, match="conflicto"):
        await poll_once(client, Recorder(), None, sleep=Sleeps())


async def test_any_other_client_error_also_stops_polling(telegram: FakeTelegram, client: TelegramClient) -> None:
    # Telegram answers 404 to a malformed token: asking again would get the same answer.
    telegram.answer("getUpdates", failure(404, "Not Found"))
    sleeps = Sleeps()

    with pytest.raises(PollingStoppedError, match="rechaza la petición"):
        await poll_once(client, Recorder(), None, sleep=sleeps)

    assert telegram.methods().count("getUpdates") == 1
    assert sleeps.calls == []


# --- Base de datos no disponible al recibir un update --------------------------------


async def test_an_update_that_cannot_be_registered_is_asked_for_again(telegram: FakeTelegram, client: TelegramClient) -> None:
    telegram.answer("getUpdates", ok([text_update(101), text_update(102), text_update(103)]))
    process = Recorder(failing={102: EventNotRegisteredError("no se pudo registrar")})
    sleeps = Sleeps()

    assert await poll_once(client, process, None, sleep=sleeps) == 102

    assert process.seen == [101, 102]
    assert sleeps.calls == [RETRY_DELAY_SECONDS]


async def test_with_the_database_down_the_update_is_not_processed_and_the_offset_stays(telegram: FakeTelegram, client: TelegramClient) -> None:
    telegram.answer("getUpdates", ok([text_update(101)]))
    channel = FakeChannel()
    engine = create_engine(DatabaseSettings(url=SecretStr(DOWN_DATABASE)))
    try:
        process = partial(dispatch, sessions=create_session_factory(engine), handler=echo, channel=channel)

        assert await poll_once(client, process, None, sleep=Sleeps()) == 101
    finally:
        await engine.dispose()

    assert channel.actions == []


# --- Configuración del canal --------------------------------------------------------


def test_polling_without_token_ends_naming_the_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(DATABASE_URL, DOWN_DATABASE)
    monkeypatch.delenv(TELEGRAM_BOT_TOKEN, raising=False)

    with pytest.raises(SystemExit) as caught:
        main()

    assert TELEGRAM_BOT_TOKEN in str(caught.value.code)
