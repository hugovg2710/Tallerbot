"""Bookings at the same time, with real transactions: one connection per customer.

The ``session`` fixture shares a single connection that is always rolled back, so
it cannot race. Here the data is really committed, in the migrations database.
"""

import asyncio
from collections.abc import AsyncIterator

import pytest
from booking_support import BookingWorkshop, at, offer_for, save, seed_booking_workshop
from database_support import alembic, connect, migrations_database
from sqlalchemy import delete, func, insert, select
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from tallerbot.db.config import DatabaseSettings
from tallerbot.db.models import AgendaBlock, Appointment, Mechanic
from tallerbot.db.session import create_engine, create_session_factory
from tallerbot.services.booking import AlreadyBooked, BookingResult, Confirmed, Offer, SlotTaken, confirm_offer

# A race depends on timing: one green run proves little.
repeated = pytest.mark.parametrize("attempt", range(20))

PRESSED = at(11, 8, 5)

Sessions = async_sessionmaker[AsyncSession]


@pytest.fixture(scope="module")
def committed_settings(test_settings: DatabaseSettings) -> DatabaseSettings:
    """Migrate the database once for the whole module."""
    settings = migrations_database(test_settings)
    alembic(settings, "downgrade", "base")
    alembic(settings, "upgrade", "head")
    return settings


@pytest.fixture
async def engine(committed_settings: DatabaseSettings) -> AsyncIterator[AsyncEngine]:
    """Empty tables and two connections already open, so both presses start level."""
    with connect(committed_settings) as connection:
        connection.execute("TRUNCATE mechanics, customers, service_types, workshop_closures RESTART IDENTITY CASCADE")
    engine = create_engine(committed_settings)
    async with engine.connect(), engine.connect():
        pass
    yield engine
    await engine.dispose()


@pytest.fixture
def sessions(engine: AsyncEngine) -> Sessions:
    return create_session_factory(engine)


@pytest.fixture
async def booking(sessions: Sessions) -> BookingWorkshop:
    async with sessions() as session:
        return await seed_booking_workshop(session)


async def new_offer(sessions: Sessions, booking: BookingWorkshop, **changes) -> Offer:
    async with sessions() as session:
        return await offer_for(session, booking, **changes)


async def press(sessions: Sessions, offer: Offer, index: int = 0, chat: str = "cust-1") -> BookingResult:
    async with sessions() as session:
        return await confirm_offer(session, offer_id=offer.id, slot_index=index, chat_id=chat, now=PRESSED)


async def appointment_count(sessions: Sessions) -> int:
    async with sessions() as session:
        return await session.scalar(select(func.count()).select_from(Appointment))


@repeated
async def test_two_customers_same_slot(sessions: Sessions, booking: BookingWorkshop, attempt: int) -> None:
    mine = await new_offer(sessions, booking)
    theirs = await new_offer(sessions, booking, customer_id=booking.other_customer_id, chat_id=booking.other_chat)

    results = await asyncio.gather(press(sessions, mine), press(sessions, theirs, chat=booking.other_chat))

    assert sorted(type(result).__name__ for result in results) == [Confirmed.__name__, SlotTaken.__name__]
    assert await appointment_count(sessions) == 1


@repeated
async def test_one_customer_two_offers(sessions: Sessions, booking: BookingWorkshop, attempt: int) -> None:
    first = await new_offer(sessions, booking)
    second = await new_offer(sessions, booking)

    results = await asyncio.gather(press(sessions, first, 0), press(sessions, second, 1))

    assert sorted(type(result).__name__ for result in results) == [AlreadyBooked.__name__, Confirmed.__name__]
    assert await appointment_count(sessions) == 1


@repeated
async def test_same_offer_twice(sessions: Sessions, booking: BookingWorkshop, attempt: int) -> None:
    offer = await new_offer(sessions, booking)

    first, second = await asyncio.gather(press(sessions, offer), press(sessions, offer))

    assert sorted((first.created, second.created)) == [False, True]
    assert first.appointment_id == second.appointment_id
    assert await appointment_count(sessions) == 1


@repeated
async def test_back_to_back_slots_at_once(sessions: Sessions, booking: BookingWorkshop, attempt: int) -> None:
    mine = await new_offer(sessions, booking)
    # The second offer is made while 9:00-10:30 is blocked, so it starts at 10:30.
    async with sessions() as session:
        await save(session, booking.block(at(11, 9), at(11, 10, 30)))
    theirs = await new_offer(sessions, booking, customer_id=booking.other_customer_id, chat_id=booking.other_chat)
    async with sessions.begin() as session:
        await session.execute(delete(AgendaBlock))
    assert (mine.slots[0].start, theirs.slots[0].start) == (at(11, 9), at(11, 10, 30))

    results = await asyncio.gather(press(sessions, mine), press(sessions, theirs, chat=booking.other_chat))

    assert all(isinstance(result, Confirmed) for result in results)
    assert await appointment_count(sessions) == 2


async def test_confirmation_waits_for_its_turn(engine: AsyncEngine, sessions: Sessions, booking: BookingWorkshop) -> None:
    offer = await new_offer(sessions, booking)

    async with engine.connect() as holder:
        await holder.execute(select(Mechanic.id).where(Mechanic.id == booking.mechanic_id).with_for_update())
        pressing = asyncio.create_task(press(sessions, offer))
        await asyncio.sleep(0.5)
        assert not pressing.done()
        # Only a confirmation that takes the turn before checking can see this block.
        await holder.execute(insert(AgendaBlock).values(mechanic_id=booking.mechanic_id, period=Range(at(11, 9), at(11, 10), bounds="[)")))
        await holder.commit()
        result = await asyncio.wait_for(pressing, timeout=5)

    assert result == SlotTaken()
    assert await appointment_count(sessions) == 0
