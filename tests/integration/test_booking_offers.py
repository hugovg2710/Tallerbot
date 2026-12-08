"""Creation of booking offers against a real agenda."""

from datetime import timedelta

import pytest
from booking_support import NOW, BookingWorkshop, at, offer_for, save, seed_booking_workshop
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from tallerbot.db.errors import ActiveMechanicError
from tallerbot.db.models import BookingOffer, Mechanic, WorkshopClosure
from tallerbot.domain.enums import ServiceType, Urgency
from tallerbot.services.booking import OFFER_TTL


@pytest.fixture
async def booking(session: AsyncSession) -> BookingWorkshop:
    return await seed_booking_workshop(session)


async def saved_offers(session: AsyncSession) -> int:
    count = await session.scalar(select(func.count()).select_from(BookingOffer))
    await session.commit()
    return count


async def test_offer_is_saved_with_its_slots_and_expiry(session: AsyncSession, booking: BookingWorkshop) -> None:
    offer = await offer_for(session, booking)

    assert [slot.start for slot in offer.slots] == [at(11, 9), at(11, 16), at(12, 9), at(12, 16)]
    assert offer.expires_at == NOW + OFFER_TTL == at(11, 8, 15)
    row = await session.get(BookingOffer, offer.id)
    assert (row.customer_id, row.chat_id, row.service_type, row.urgency) == (booking.customer_id, booking.chat, "brakes", "medium")
    assert row.expires_at == offer.expires_at
    assert row.consumed_at is None
    assert len(row.slots) == 4


async def test_offer_respects_closed_days_and_appointments(session: AsyncSession, booking: BookingWorkshop) -> None:
    taken = booking.appointment(at(12, 9), at(12, 10, 30), customer_id=booking.other_customer_id)
    await save(session, WorkshopClosure(day=NOW.date()), taken)

    offer = await offer_for(session, booking)

    assert all(slot.start.date() != NOW.date() for slot in offer.slots)
    assert all(slot.end <= at(12, 9) or slot.start >= at(12, 10, 30) for slot in offer.slots)


async def test_widened_search_also_sees_what_is_busy(session: AsyncSession, booking: BookingWorkshop) -> None:
    await save(session, booking.block(at(11, 0), at(13, 0)), booking.appointment(at(13, 9), at(13, 10), customer_id=booking.other_customer_id))

    offer = await offer_for(session, booking, urgency=Urgency.CRITICAL)

    assert {slot.start.date() for slot in offer.slots} == {at(13, 0).date()}
    assert all(slot.start >= at(13, 10) for slot in offer.slots)


async def test_closures_and_appointments_120_days_ahead_are_loaded(session: AsyncSession, booking: BookingWorkshop) -> None:
    last_searchable = at(10, 0, month=5).date()  # today + 119
    closures = [WorkshopClosure(day=NOW.date() + timedelta(days=n)) for n in range((last_searchable - NOW.date()).days)]
    taken = booking.appointment(at(10, 9, month=5), at(10, 10, month=5), customer_id=booking.other_customer_id)
    await save(session, *closures, taken)

    offer = await offer_for(session, booking, urgency=Urgency.LOW)

    assert {slot.start.date() for slot in offer.slots} == {last_searchable}
    assert all(slot.start >= at(10, 10, month=5) for slot in offer.slots)


async def test_other_service_saves_no_offer(session: AsyncSession, booking: BookingWorkshop) -> None:
    assert await offer_for(session, booking, service=ServiceType.OTHER) is None
    assert await saved_offers(session) == 0


async def test_full_agenda_saves_no_offer(session: AsyncSession, booking: BookingWorkshop) -> None:
    await save(session, booking.block(NOW, NOW + timedelta(days=121)))

    assert await offer_for(session, booking) is None
    assert await saved_offers(session) == 0


async def test_no_active_mechanic_is_an_error(session: AsyncSession, booking: BookingWorkshop) -> None:
    await session.execute(update(Mechanic).values(active=False))
    await session.commit()

    with pytest.raises(ActiveMechanicError):
        await offer_for(session, booking)
    assert await saved_offers(session) == 0


async def test_two_active_mechanics_are_an_error(session: AsyncSession, booking: BookingWorkshop) -> None:
    await save(session, Mechanic(name="Otro", telegram_chat_id="mech-2"))

    with pytest.raises(ActiveMechanicError):
        await offer_for(session, booking)
    assert await saved_offers(session) == 0


async def test_now_without_zone_is_rejected(session: AsyncSession, booking: BookingWorkshop) -> None:
    with pytest.raises(ValueError, match="zona horaria"):
        await offer_for(session, booking, now=NOW.replace(tzinfo=None))
    assert await saved_offers(session) == 0
