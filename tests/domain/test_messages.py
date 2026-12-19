from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from tallerbot.domain.enums import Channel
from tallerbot.domain.models import ButtonPress, InboundMessage

NOW = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)


def message(**overrides) -> InboundMessage:
    fields = {"channel": "telegram", "chat_id": "42", "external_id": "m1", "text": "Hola", "sender_name": "Ana", "received_at": NOW}
    return InboundMessage(**{**fields, **overrides})


def press(**overrides) -> ButtonPress:
    fields = {"channel": "telegram", "chat_id": "42", "external_id": "b1", "message_id": "7", "data": "slot:1", "received_at": NOW}
    return ButtonPress(**{**fields, **overrides})


# --- InboundMessage text ----------------------------------------------------


def test_complete_message_is_created() -> None:
    m = message()
    assert m.channel is Channel.TELEGRAM
    assert m.text == "Hola"
    assert m.sender_name == "Ana"


def test_whitespace_around_text_is_stripped() -> None:
    assert message(text="  Hola \n").text == "Hola"


@pytest.mark.parametrize("text", ["", "   ", " \n\t "])
def test_blank_text_is_rejected(text) -> None:
    with pytest.raises(ValidationError):
        message(text=text)


def test_text_of_2000_characters_is_accepted() -> None:
    assert len(message(text="a" * 2000).text) == 2000


def test_text_of_2001_characters_is_rejected() -> None:
    with pytest.raises(ValidationError):
        message(text="a" * 2001)


def test_length_limit_is_measured_after_stripping() -> None:
    assert len(message(text="  " + "a" * 2000 + "  ").text) == 2000


def test_length_is_counted_in_python_characters() -> None:
    # An emoji is 2 UTF-16 units for Telegram but 1 character for Python.
    assert len(message(text="👍" * 2000).text) == 2000


# --- InboundMessage other fields --------------------------------------------


@pytest.mark.parametrize("sender", [None, "", "   "])
def test_sender_name_is_optional_and_blank_means_none(sender) -> None:
    assert message(sender_name=sender).sender_name is None


def test_sender_name_can_be_omitted() -> None:
    fields = {"channel": "telegram", "chat_id": "42", "external_id": "m1", "text": "Hola", "received_at": NOW}
    assert InboundMessage(**fields).sender_name is None  # type: ignore[arg-type]


@pytest.mark.parametrize("field", ["chat_id", "external_id"])
@pytest.mark.parametrize("value", ["", "   "])
def test_blank_identifiers_are_rejected(field, value) -> None:
    with pytest.raises(ValidationError):
        message(**{field: value})


def test_unknown_channel_is_rejected() -> None:
    with pytest.raises(ValidationError):
        message(channel="telegarm")


def test_reception_without_timezone_is_rejected() -> None:
    with pytest.raises(ValidationError):
        message(received_at=datetime(2026, 12, 1, 9, 0))


def test_message_is_immutable() -> None:
    m = message()
    with pytest.raises(ValidationError):
        m.text = "Otro"  # type: ignore[misc]


# --- ButtonPress ------------------------------------------------------------


def test_valid_press_is_created() -> None:
    p = press()
    assert p.data == "slot:1"
    assert p.message_id == "7"


@pytest.mark.parametrize("value", ["", "   "])
def test_press_blank_message_id_is_rejected(value) -> None:
    with pytest.raises(ValidationError):
        press(message_id=value)


def test_press_without_message_id_is_rejected() -> None:
    fields = {"channel": "telegram", "chat_id": "42", "external_id": "b1", "data": "slot:1", "received_at": NOW}
    with pytest.raises(ValidationError):
        ButtonPress(**fields)  # type: ignore[arg-type]


@pytest.mark.parametrize("data", ["", "   ", "\n"])
def test_blank_button_data_is_rejected(data) -> None:
    with pytest.raises(ValidationError):
        press(data=data)


def test_button_data_is_stripped() -> None:
    assert press(data=" slot:1 ").data == "slot:1"


@pytest.mark.parametrize("field", ["chat_id", "external_id"])
def test_press_blank_identifiers_are_rejected(field) -> None:
    with pytest.raises(ValidationError):
        press(**{field: ""})


def test_press_reception_without_timezone_is_rejected() -> None:
    with pytest.raises(ValidationError):
        press(received_at=datetime(2026, 12, 1, 9, 0))


def test_press_unknown_channel_is_rejected() -> None:
    with pytest.raises(ValidationError):
        press(channel="whatsapp")


def test_press_is_immutable() -> None:
    p = press()
    with pytest.raises(ValidationError):
        p.data = "otro"  # type: ignore[misc]
    assert p.data == "slot:1"
