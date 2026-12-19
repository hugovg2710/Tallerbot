"""Registering inbound events from the application, against PostgreSQL."""

import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from tallerbot.db.models import InboundEvent
from tallerbot.domain.enums import Channel
from tallerbot.repositories.events import DONE, FAILED, RECEIVED, InboundEventRepository

TOKEN_IN_TEXT = "test-bot-token-not-real"


async def stored(session: AsyncSession, event_id: str = "1001") -> InboundEvent:
    row = await session.scalar(select(InboundEvent).where(InboundEvent.channel == "telegram", InboundEvent.event_id == event_id).execution_options(populate_existing=True))
    assert row is not None
    return row


# --- Registro de eventos entrantes desde la aplicación --------------------------------


async def test_a_new_event_is_registered_as_received(session: AsyncSession) -> None:
    assert await InboundEventRepository(session).register(Channel.TELEGRAM, "1001") is True

    row = await stored(session)
    assert (row.status, row.processed_at, row.error) == (RECEIVED, None, None)
    assert row.received_at.tzinfo is not None


async def test_a_repeated_event_is_not_new_and_is_left_as_it_was(session: AsyncSession) -> None:
    events = InboundEventRepository(session)
    await events.register(Channel.TELEGRAM, "1001")
    await events.mark(Channel.TELEGRAM, "1001")
    before = await stored(session)
    snapshot = (before.status, before.received_at, before.processed_at)

    assert await events.register(Channel.TELEGRAM, "1001") is False

    after = await stored(session)
    assert (after.status, after.received_at, after.processed_at) == snapshot


async def test_ten_simultaneous_registrations_give_exactly_one_new(committed_sessions: async_sessionmaker[AsyncSession]) -> None:
    async def register() -> bool:
        async with committed_sessions.begin() as session:
            return await InboundEventRepository(session).register(Channel.TELEGRAM, "1001")

    results = await asyncio.gather(*(register() for _ in range(10)))

    assert sorted(results) == [False] * 9 + [True]


# --- Estado final de un evento entrante -------------------------------------------------


async def test_a_done_event_has_its_end_and_no_error(session: AsyncSession) -> None:
    events = InboundEventRepository(session)
    await events.register(Channel.TELEGRAM, "1001")

    await events.mark(Channel.TELEGRAM, "1001")

    row = await stored(session)
    assert (row.status, row.error) == (DONE, None)
    assert row.processed_at is not None


async def test_a_failed_event_keeps_the_type_of_the_error_and_never_its_text(session: AsyncSession) -> None:
    events = InboundEventRepository(session)
    await events.register(Channel.TELEGRAM, "1001")

    await events.mark(Channel.TELEGRAM, "1001", RuntimeError(f"fallo con {TOKEN_IN_TEXT}"))

    row = await stored(session)
    assert (row.status, row.error) == (FAILED, "RuntimeError")
    assert row.processed_at is not None
