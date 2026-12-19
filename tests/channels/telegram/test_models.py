"""The Bot API models: every example validates and unknown fields do not break anything."""

import pytest
from telegram_support import FIXTURES, load_update, update_json

from tallerbot.channels.telegram.models import TgMessage, TgUpdate, TgUser

NAMES = sorted(path.stem for path in FIXTURES.glob("*.json"))
CASES = sorted(
    [
        "private_text",
        "button_press",
        "group_text",
        "group_button_press",
        "photo",
        "edited_text",
        "unknown",
        "button_press_without_data",
        "button_press_without_message",
    ]
)


def test_there_is_one_example_per_case() -> None:
    assert NAMES == CASES


@pytest.mark.parametrize("name", NAMES)
def test_every_example_validates(name: str) -> None:
    assert load_update(name).update_id == update_json(name)["update_id"]


def test_from_is_read_into_from_() -> None:
    message = load_update("private_text").message

    assert message is not None
    assert message.from_ is not None
    assert message.from_.first_name == "Ana"


def test_a_model_can_be_built_by_field_name() -> None:
    message = TgMessage(message_id=1, date=0, chat={"id": 1, "type": "private"}, from_=TgUser(id=1, first_name="Ana"))

    assert message.from_ is not None


def test_unknown_fields_are_ignored() -> None:
    data = update_json("private_text")
    data["brand_new_field"] = {"anything": 1}
    data["message"]["another_new_field"] = [1, 2]

    assert TgUpdate.model_validate(data).message is not None


def test_an_unknown_update_type_has_none_of_the_known_fields() -> None:
    update = load_update("unknown")

    assert (update.message, update.edited_message, update.callback_query) == (None, None, None)
