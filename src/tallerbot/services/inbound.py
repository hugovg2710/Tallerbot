"""The common path of every inbound event: register, process once and save how it ended."""

import logging
import traceback
from collections.abc import Awaitable, Callable

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from tallerbot.domain.enums import Channel
from tallerbot.repositories.events import InboundEventRepository

logger = logging.getLogger(__name__)

Work = Callable[[], Awaitable[None]]


class EventNotRegisteredError(RuntimeError):
    """The event could not be registered (usually, the database is down). Nothing was processed."""


def failure_report(error: BaseException) -> str:
    """The type of an error and where it happened, without its text.

    The text of an exception may copy the customer's message (a plate, a phone),
    so logs get the type and the file, line and function of each step only. The
    source line of each step is left out too: it may hold literal text.
    """
    steps = [f'  File "{frame.filename}", line {frame.lineno}, in {frame.name}' for frame in traceback.extract_tb(error.__traceback__)]
    return "\n".join([type(error).__name__, *steps])


async def process_event(sessions: async_sessionmaker[AsyncSession], channel: Channel, event_id: str, work: Work) -> bool:
    """Run ``work`` once per event; return False if the event had already arrived.

    If registering fails, raise EventNotRegisteredError: the caller decides whether to
    retry. If ``work`` fails, the error is logged and saved, and does not go up.
    """
    try:
        async with sessions.begin() as session:
            is_new = await InboundEventRepository(session).register(channel, event_id)
    except Exception as error:
        failure = type(error).__name__
    else:
        failure = None
    if failure is not None:
        # Raised outside the except block: the database error may name the server or the user.
        raise EventNotRegisteredError(f"no se pudo registrar el evento {channel.value} {event_id}: {failure}")
    if not is_new:
        logger.info("evento %s %s repetido: no se procesa otra vez", channel.value, event_id)
        return False

    outcome: BaseException | None = None
    try:
        await work()
    except Exception as error:
        outcome = error
        logger.error("evento %s %s fallido: %s", channel.value, event_id, failure_report(error))

    try:
        async with sessions.begin() as session:
            await InboundEventRepository(session).mark(channel, event_id, outcome)
    except Exception as error:
        # The event stays as received; a redelivery would be discarded as repeated.
        logger.error("evento %s %s: no se pudo guardar su estado final: %s", channel.value, event_id, type(error).__name__)
    return True
