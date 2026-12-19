"""The channel interface (services.channel.ChannelGateway) on Telegram."""

from typing import Any

from tallerbot.channels.telegram.client import TelegramClient, TelegramError
from tallerbot.services.channel import Keyboard

# Telegram's limit for callback_data, in bytes: "Opción" is 6 characters but 7 bytes.
MAX_BUTTON_DATA_BYTES = 64


class ButtonDataTooLongError(ValueError):
    """The data of a button does not fit in Telegram's 64 bytes."""


class TelegramGateway:
    """Sends texts with buttons, answers presses and removes buttons."""

    def __init__(self, client: TelegramClient) -> None:
        self._client = client

    async def send(self, chat_id: str, text: str, buttons: Keyboard = ()) -> str:
        """Send a text with optional rows of buttons and return the id of the message sent."""
        payload: dict[str, Any] = {"chat_id": chat_id, "text": text}
        if buttons:
            payload["reply_markup"] = {"inline_keyboard": [[_button(button.label, button.data) for button in row] for row in buttons]}
        result = await self._client.call("sendMessage", payload)
        message_id = result.get("message_id") if isinstance(result, dict) else None
        if not isinstance(message_id, int):
            raise TelegramError("sendMessage", "respuesta sin identificador del mensaje")
        return str(message_id)

    async def ack_button(self, press_id: str) -> None:
        """Answer the press, so the button stops showing as loading."""
        await self._client.call("answerCallbackQuery", {"callback_query_id": press_id})

    async def clear_buttons(self, chat_id: str, message_id: str) -> None:
        """Leave the message without buttons: without reply_markup, Telegram removes them."""
        await self._client.call("editMessageReplyMarkup", {"chat_id": chat_id, "message_id": int(message_id)})


def _button(label: str, data: str) -> dict[str, str]:
    """A button as Telegram expects it. The size is checked before anything is sent."""
    size = len(data.encode("utf-8"))
    if size > MAX_BUTTON_DATA_BYTES:
        raise ButtonDataTooLongError(f"el dato de un botón ocupa {size} bytes; Telegram admite como máximo {MAX_BUTTON_DATA_BYTES}")
    return {"text": label, "callback_data": data}
