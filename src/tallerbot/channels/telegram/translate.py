"""From a Telegram update to the domain types the core understands."""

import logging
from datetime import datetime

from tallerbot.channels.telegram.models import TgCallbackQuery, TgMessage, TgUpdate
from tallerbot.domain.enums import Channel
from tallerbot.domain.models import ButtonPress, InboundMessage

logger = logging.getLogger(__name__)

# The domain limit. Telegram allows 4096, so longer texts are cut here.
MAX_TEXT_LENGTH = 2000


def to_domain(update: TgUpdate, received_at: datetime) -> InboundMessage | ButtonPress | None:
    """The message or button press of the update, or None if TallerBot ignores it.

    Only private chats count. Whatever is ignored is logged with the update id and
    the reason, never with its text or who sent it.
    """
    if update.message is not None:
        return _message(update.update_id, update.message, received_at)
    if update.callback_query is not None:
        return _press(update.update_id, update.callback_query, received_at)
    _ignore(update.update_id, "mensaje editado" if update.edited_message is not None else "tipo de update no tratado")
    return None


def _message(update_id: int, message: TgMessage, received_at: datetime) -> InboundMessage | None:
    if message.chat.type != "private":
        _ignore(update_id, f"chat {message.chat.type}, no privado")
        return None
    text = (message.text or "").strip()
    if not text:
        _ignore(update_id, "mensaje sin texto")
        return None
    if len(text) > MAX_TEXT_LENGTH:
        logger.info("update %s: texto recortado de %d a %d caracteres", update_id, len(text), MAX_TEXT_LENGTH)
        text = text[:MAX_TEXT_LENGTH]
    return InboundMessage(
        channel=Channel.TELEGRAM,
        chat_id=str(message.chat.id),
        # message_id is only unique inside a chat.
        external_id=f"{message.chat.id}:{message.message_id}",
        text=text,
        sender_name=message.from_.first_name if message.from_ is not None else None,
        received_at=received_at,
    )


def _press(update_id: int, query: TgCallbackQuery, received_at: datetime) -> ButtonPress | None:
    if query.data is None or not query.data.strip():
        _ignore(update_id, "pulsación sin dato")
        return None
    if query.message is None:
        _ignore(update_id, "pulsación sin mensaje")
        return None
    if query.message.chat.type != "private":
        _ignore(update_id, f"pulsación en un chat {query.message.chat.type}, no privado")
        return None
    return ButtonPress(
        channel=Channel.TELEGRAM,
        chat_id=str(query.message.chat.id),
        # The callback query id: unique in Telegram and the one answerCallbackQuery asks for.
        external_id=query.id,
        message_id=str(query.message.message_id),
        data=query.data,
        received_at=received_at,
    )


def _ignore(update_id: int, reason: str) -> None:
    logger.info("update %s ignorado: %s", update_id, reason)
