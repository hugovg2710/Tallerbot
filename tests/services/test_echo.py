"""The provisional echo, with a fake channel."""

from datetime import UTC, datetime

from telegram_support import FakeChannel

from tallerbot.domain.enums import Channel
from tallerbot.domain.models import ButtonPress, InboundMessage
from tallerbot.services.echo import echo

NOW = datetime(2026, 12, 19, 10, 0, tzinfo=UTC)
ECHO_KEYBOARD = ((("Opción 1", "echo:1"), ("Opción 2", "echo:2")),)


def press(data: str) -> ButtonPress:
    return ButtonPress(channel=Channel.TELEGRAM, chat_id="111111111", external_id="cb-1", message_id="6", data=data, received_at=NOW)


async def test_a_message_is_echoed_with_two_buttons() -> None:
    channel = FakeChannel()

    await echo(InboundMessage(channel=Channel.TELEGRAM, chat_id="111111111", external_id="111111111:5", text="hola", received_at=NOW), channel)

    assert channel.actions == [("send", "111111111", "Recibido: hola", ECHO_KEYBOARD)]


async def test_a_press_is_answered_its_buttons_removed_and_named() -> None:
    channel = FakeChannel()

    await echo(press("echo:2"), channel)

    assert channel.actions == [("ack", "cb-1"), ("clear", "111111111", "6"), ("send", "111111111", "Has pulsado: Opción 2", ())]


async def test_a_press_with_unknown_data_is_only_answered() -> None:
    channel = FakeChannel()

    await echo(press("slot:3"), channel)

    assert channel.actions == [("ack", "cb-1")]
