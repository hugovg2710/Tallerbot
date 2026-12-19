"""From a Telegram update to the domain: what is translated, what is ignored and what is logged."""

import logging
from datetime import UTC, datetime

import pytest
from telegram_support import load_update, update_json

from tallerbot.channels.telegram.models import TgUpdate
from tallerbot.channels.telegram.translate import to_domain
from tallerbot.domain.enums import Channel
from tallerbot.domain.models import ButtonPress, InboundMessage

RECEIVED = datetime(2026, 12, 19, 10, 0, tzinfo=UTC)


@pytest.fixture
def logs(caplog: pytest.LogCaptureFixture) -> pytest.LogCaptureFixture:
    caplog.set_level(logging.INFO, logger="tallerbot.channels.telegram.translate")
    return caplog


def with_text(text: str, chat_id: int = 111111111, message_id: int = 5) -> TgUpdate:
    data = update_json("private_text")
    data["message"] |= {"text": text, "message_id": message_id, "chat": {"id": chat_id, "type": "private"}}
    return TgUpdate.model_validate(data)


# --- Mensaje de texto traducido al dominio ------------------------------------


def test_a_private_text_becomes_an_inbound_message() -> None:
    message = to_domain(load_update("private_text"), RECEIVED)

    assert message == InboundMessage(channel=Channel.TELEGRAM, chat_id="111111111", external_id="111111111:5", text="hola", sender_name="Ana", received_at=RECEIVED)


def test_the_same_message_number_in_two_chats_gives_two_external_ids() -> None:
    first = to_domain(with_text("hola", chat_id=111111111, message_id=9), RECEIVED)
    second = to_domain(with_text("hola", chat_id=333333333, message_id=9), RECEIVED)

    assert isinstance(first, InboundMessage)
    assert isinstance(second, InboundMessage)
    assert first.external_id != second.external_id


def test_a_message_without_sender_has_no_name() -> None:
    data = update_json("private_text")
    del data["message"]["from"]

    message = to_domain(TgUpdate.model_validate(data), RECEIVED)

    assert isinstance(message, InboundMessage)
    assert message.sender_name is None


# --- Pulsación traducida al dominio -------------------------------------------


def test_a_press_becomes_a_button_press_with_its_message() -> None:
    press = to_domain(load_update("button_press"), RECEIVED)

    assert press == ButtonPress(channel=Channel.TELEGRAM, chat_id="111111111", external_id="4772339183470000001", message_id="6", data="echo:1", received_at=RECEIVED)


# --- Updates ignorados ----------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "reason"),
    [
        ("group_text", "no privado"),
        ("photo", "sin texto"),
        ("edited_text", "editado"),
        ("unknown", "no tratado"),
        ("button_press_without_data", "sin dato"),
        ("button_press_without_message", "sin mensaje"),
        ("group_button_press", "no privado"),
    ],
)
def test_other_updates_are_ignored_and_logged_with_their_reason(logs: pytest.LogCaptureFixture, name: str, reason: str) -> None:
    update = load_update(name)

    assert to_domain(update, RECEIVED) is None
    assert str(update.update_id) in logs.text
    assert reason in logs.text


@pytest.mark.parametrize("text", ["   ", "\n\t "])
def test_a_text_with_only_spaces_is_ignored(logs: pytest.LogCaptureFixture, text: str) -> None:
    assert to_domain(with_text(text), RECEIVED) is None
    assert "sin texto" in logs.text


@pytest.mark.parametrize("name", ["group_text", "edited_text", "group_button_press"])
def test_ignored_updates_leave_no_personal_data_in_the_logs(logs: pytest.LogCaptureFixture, name: str) -> None:
    to_domain(load_update(name), RECEIVED)

    assert "1234BCD" not in logs.text
    assert "Recibido" not in logs.text
    assert "Luis" not in logs.text
    assert "Ana" not in logs.text


# --- Texto largo recortado ------------------------------------------------------


def test_a_text_of_2500_characters_is_cut_to_2000_and_logged(logs: pytest.LogCaptureFixture) -> None:
    message = to_domain(with_text("x" * 2500), RECEIVED)

    assert isinstance(message, InboundMessage)
    assert message.text == "x" * 2000
    assert "2500" in logs.text
    assert "x" * 20 not in logs.text


def test_a_text_of_2000_characters_is_kept_whole_without_log(logs: pytest.LogCaptureFixture) -> None:
    message = to_domain(with_text("x" * 2000), RECEIVED)

    assert isinstance(message, InboundMessage)
    assert message.text == "x" * 2000
    assert "recortado" not in logs.text


def test_the_cut_counts_after_removing_outer_spaces(logs: pytest.LogCaptureFixture) -> None:
    message = to_domain(with_text("   " + "x" * 2000 + "   "), RECEIVED)

    assert isinstance(message, InboundMessage)
    assert len(message.text) == 2000
    assert "recortado" not in logs.text


def test_a_cut_that_ends_in_a_space_still_gives_a_valid_message() -> None:
    message = to_domain(with_text("x" * 1999 + " " + "y" * 600), RECEIVED)

    assert isinstance(message, InboundMessage)
    assert message.text == "x" * 1999
