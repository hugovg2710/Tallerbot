"""One Telegram update through the common path, the same for polling and webhook."""

from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from tallerbot.channels.telegram.models import TgUpdate
from tallerbot.channels.telegram.translate import to_domain
from tallerbot.domain.enums import Channel
from tallerbot.services.channel import ChannelGateway, Handler
from tallerbot.services.inbound import process_event


def _utc_now() -> datetime:
    return datetime.now(UTC)


async def dispatch(update: TgUpdate, *, sessions: async_sessionmaker[AsyncSession], handler: Handler, channel: ChannelGateway, now: Callable[[], datetime] = _utc_now) -> bool:
    """Process the update once: translate it and hand it to the handler.

    The reception instant is the system's, in UTC, not Telegram's date. Returns
    False if the update had already arrived. Raises EventNotRegisteredError if it
    could not be registered.
    """
    received_at = now()

    async def work() -> None:
        event = to_domain(update, received_at)
        if event is not None:
            await handler(event, channel)

    return await process_event(sessions, Channel.TELEGRAM, str(update.update_id), work)
