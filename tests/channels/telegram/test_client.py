"""The Bot API client: checked answers, time limits and a token that never leaks."""

import logging
import traceback
from collections.abc import AsyncIterator

import httpx
import pytest
from telegram_support import FAKE_TOKEN, FakeTelegram, failure, ok

from tallerbot.channels.telegram.client import LONG_POLL_SECONDS, TelegramClient, TelegramError, quiet_http_logs


@pytest.fixture
def telegram() -> FakeTelegram:
    return FakeTelegram()


@pytest.fixture
async def client(telegram: FakeTelegram) -> AsyncIterator[TelegramClient]:
    async with telegram.http() as http:
        yield telegram.client(http)


def leaks(error: BaseException) -> bool:
    """True if the token shows in the error or anywhere in its printed traceback."""
    return FAKE_TOKEN in str(error) or FAKE_TOKEN in "".join(traceback.format_exception(error))


async def test_a_call_returns_the_result(telegram: FakeTelegram, client: TelegramClient) -> None:
    telegram.answer("getMe", ok({"id": 7000000001, "is_bot": True, "first_name": "TallerBot demo"}))

    assert (await client.call("getMe"))["id"] == 7000000001
    assert telegram.calls[0].url.endswith("/getMe")


# --- Respuestas de Telegram comprobadas -----------------------------------------


async def test_a_blocked_bot_fails_with_telegrams_reason(telegram: FakeTelegram, client: TelegramClient) -> None:
    telegram.answer("sendMessage", failure(403, "Forbidden: bot was blocked by the user"))

    with pytest.raises(TelegramError, match="Forbidden: bot was blocked by the user") as caught:
        await client.call("sendMessage", {"chat_id": "1", "text": "hola"})

    assert caught.value.error_code == 403


async def test_a_failure_with_status_200_fails(telegram: FakeTelegram, client: TelegramClient) -> None:
    telegram.answer("sendMessage", httpx.Response(200, json={"ok": False, "description": "Bad Request: chat not found"}))

    with pytest.raises(TelegramError, match="chat not found"):
        await client.call("sendMessage", {"chat_id": "1", "text": "hola"})


@pytest.mark.parametrize("response", [httpx.Response(502, text="<html>Bad Gateway</html>"), httpx.Response(200, text="no es json"), httpx.Response(200, json={"result": True}), httpx.Response(200, json=[1, 2])])
async def test_an_answer_that_is_not_from_the_bot_api_fails(telegram: FakeTelegram, client: TelegramClient, response: httpx.Response) -> None:
    telegram.answer("getMe", response)

    with pytest.raises(TelegramError, match="no es de la Bot API"):
        await client.call("getMe")


async def test_an_invalid_list_of_updates_fails(telegram: FakeTelegram, client: TelegramClient) -> None:
    telegram.answer("getUpdates", ok([{"no_update_id": 1}]))

    with pytest.raises(TelegramError, match="no válidos"):
        await client.get_updates(None)


# --- Tiempo máximo de las llamadas a Telegram -----------------------------------


async def test_a_timeout_fails_with_a_channel_error(telegram: FakeTelegram, client: TelegramClient) -> None:
    telegram.answer("getMe", httpx.ReadTimeout("timed out"))

    with pytest.raises(TelegramError, match="tiempo de espera agotado") as caught:
        await client.call("getMe")

    assert caught.value.error_code is None


async def test_every_call_has_a_time_limit_and_long_polling_waits_longer(telegram: FakeTelegram, client: TelegramClient) -> None:
    telegram.answer("getUpdates", ok([]))

    await client.call("getMe")
    await client.get_updates(None)

    normal, long_poll = (call.timeout["read"] for call in telegram.calls)
    assert normal is not None
    assert long_poll is not None
    assert telegram.calls[1].payload["timeout"] == LONG_POLL_SECONDS
    assert long_poll > LONG_POLL_SECONDS > normal


# --- Token del bot nunca expuesto ----------------------------------------------


@pytest.mark.parametrize("error", [httpx.ConnectError, httpx.ReadTimeout, httpx.RemoteProtocolError])
async def test_network_errors_never_show_the_token(telegram: FakeTelegram, caplog: pytest.LogCaptureFixture, error: type[httpx.TransportError]) -> None:
    caplog.set_level(logging.DEBUG)
    quiet_http_logs()

    def failing(request: httpx.Request) -> httpx.Response:
        # A realistic error: httpx errors may carry the URL, and the URL has the token.
        raise error(f"fallo hacia {request.url}", request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(failing)) as http:
        with pytest.raises(TelegramError) as caught:
            await telegram.client(http).call("getMe")

    assert not leaks(caught.value)
    assert caught.value.__context__ is None
    assert FAKE_TOKEN not in caplog.text


async def test_the_logs_of_a_call_never_show_the_token(telegram: FakeTelegram, client: TelegramClient, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    quiet_http_logs()

    await client.call("getMe")

    assert telegram.calls
    assert FAKE_TOKEN not in caplog.text


async def test_a_telegram_failure_never_shows_the_token(telegram: FakeTelegram, client: TelegramClient) -> None:
    telegram.answer("getMe", failure(401, "Unauthorized"))

    with pytest.raises(TelegramError) as caught:
        await client.call("getMe")

    assert not leaks(caught.value)


def test_the_printed_client_never_shows_the_token(client: TelegramClient) -> None:
    assert FAKE_TOKEN not in repr(client)
    assert FAKE_TOKEN not in str(client)
