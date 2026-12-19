"""The channel interface on Telegram: texts with buttons, presses and the 64-byte limit."""

from collections.abc import AsyncIterator

import pytest
from telegram_support import FakeTelegram

from tallerbot.channels.telegram.gateway import ButtonDataTooLongError, TelegramGateway
from tallerbot.services.channel import Button


@pytest.fixture
def telegram() -> FakeTelegram:
    return FakeTelegram()


@pytest.fixture
async def gateway(telegram: FakeTelegram) -> AsyncIterator[TelegramGateway]:
    async with telegram.http() as http:
        yield TelegramGateway(telegram.client(http))


# --- Envío con botones ----------------------------------------------------------


async def test_a_text_with_a_row_of_two_buttons(telegram: FakeTelegram, gateway: TelegramGateway) -> None:
    message_id = await gateway.send("111111111", "Elige", [[Button("Opción 1", "echo:1"), Button("Opción 2", "echo:2")]])

    (call,) = telegram.calls
    assert call.method == "sendMessage"
    assert call.payload == {
        "chat_id": "111111111",
        "text": "Elige",
        "reply_markup": {"inline_keyboard": [[{"text": "Opción 1", "callback_data": "echo:1"}, {"text": "Opción 2", "callback_data": "echo:2"}]]},
    }
    assert message_id == "1001"


async def test_a_text_without_buttons_has_no_keyboard(telegram: FakeTelegram, gateway: TelegramGateway) -> None:
    await gateway.send("111111111", "Hola")

    assert telegram.calls[0].payload == {"chat_id": "111111111", "text": "Hola"}


# --- Dato de botón limitado a 64 bytes -----------------------------------------


async def test_data_of_exactly_64_bytes_is_sent(telegram: FakeTelegram, gateway: TelegramGateway) -> None:
    data = "ñ" * 32  # 32 characters, 64 bytes

    await gateway.send("111111111", "Elige", [[Button("A", data)]])

    assert telegram.calls[0].payload["reply_markup"]["inline_keyboard"][0][0]["callback_data"] == data


async def test_data_with_accents_over_64_bytes_fails_without_calling_telegram(telegram: FakeTelegram, gateway: TelegramGateway) -> None:
    data = "á" * 25 + "x" * 15  # 40 characters, 65 bytes
    assert len(data) == 40

    with pytest.raises(ButtonDataTooLongError, match="65 bytes"):
        await gateway.send("111111111", "Elige", [[Button("A", "ok"), Button("B", data)]])

    assert telegram.calls == []


# --- Confirmación de pulsaciones y retirada de botones -------------------------


async def test_a_press_is_answered_with_its_id(telegram: FakeTelegram, gateway: TelegramGateway) -> None:
    await gateway.ack_button("4772339183470000001")

    assert [(call.method, call.payload) for call in telegram.calls] == [("answerCallbackQuery", {"callback_query_id": "4772339183470000001"})]


async def test_clearing_buttons_leaves_the_message_without_keyboard(telegram: FakeTelegram, gateway: TelegramGateway) -> None:
    await gateway.clear_buttons("111111111", "6")

    assert [(call.method, call.payload) for call in telegram.calls] == [("editMessageReplyMarkup", {"chat_id": "111111111", "message_id": 6})]
