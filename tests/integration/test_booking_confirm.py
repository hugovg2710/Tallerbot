"""Confirmation of an offer: validation, idempotency and the checks on the agenda."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from booking_support import NOW, BookingWorkshop, at, offer_for, save, seed_booking_workshop
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from tallerbot.db.errors import ActiveMechanicError
from tallerbot.db.models import Appointment, BookingOffer, Mechanic, WorkshopClosure
from tallerbot.domain.enums import ServiceType, Urgency
from tallerbot.domain.models import TimeSlot
from tallerbot.repositories.appointments import AppointmentRepository
from tallerbot.services.booking import AlreadyBooked, BookingResult, Confirmed, InvalidOffer, Offer, OfferExpired, SlotTaken, confirm_offer

PRESSED = at(11, 8, 5)


@pytest.fixture
async def booking(session: AsyncSession) -> BookingWorkshop:
    return await seed_booking_workshop(session)


@pytest.fixture
async def offer(session: AsyncSession, booking: BookingWorkshop) -> Offer:
    """Slots: Monday 11 at 9:00 and 16:00, Tuesday 12 at 9:00 and 16:00."""
    return await offer_for(session, booking)


async def press(session: AsyncSession, offer_id, index: int = 0, chat: str = "cust-1", now: datetime = PRESSED) -> BookingResult:
    return await confirm_offer(session, offer_id=offer_id, slot_index=index, chat_id=chat, now=now)


async def appointments(session: AsyncSession) -> list[Appointment]:
    rows = (await session.scalars(select(Appointment).order_by(Appointment.id).execution_options(populate_existing=True))).all()
    await session.commit()
    return list(rows)


async def consumed_at(session: AsyncSession, offer: Offer) -> datetime | None:
    value = await session.scalar(select(BookingOffer.consumed_at).where(BookingOffer.id == offer.id))
    await session.commit()
    return value


# --- a successful booking ------------------------------------------------------


async def test_confirm_creates_the_appointment_and_uses_the_offer(session: AsyncSession, booking: BookingWorkshop, offer: Offer) -> None:
    result = await press(session, offer.id)

    [created] = await appointments(session)
    assert result == Confirmed(created.id, offer.slots[0], created=True)
    assert (created.mechanic_id, created.customer_id, created.service_type, created.urgency, created.status) == (
        booking.mechanic_id,
        booking.customer_id,
        "brakes",
        "medium",
        "confirmed",
    )
    assert (created.period.lower, created.period.upper) == (at(11, 9), at(11, 10, 30))
    assert await consumed_at(session, offer) == PRESSED


async def test_back_to_back_appointment_is_confirmed(session: AsyncSession, booking: BookingWorkshop, offer: Offer) -> None:
    await save(session, booking.appointment(at(11, 10, 30), at(11, 11, 30), customer_id=booking.other_customer_id))

    assert isinstance(await press(session, offer.id), Confirmed)


async def test_slot_after_the_clock_change_starts_at_the_right_instant(session: AsyncSession, booking: BookingWorkshop) -> None:
    saturday = at(27, 8, month=3)  # the clocks change on Sunday 28
    offer = await offer_for(session, booking, now=saturday)

    await press(session, offer.id, now=saturday + timedelta(minutes=5))

    [created] = await appointments(session)
    assert created.period.lower == datetime(2027, 3, 29, 7, 0, tzinfo=UTC)


# --- offers that are not valid ---------------------------------------------------


async def test_unknown_offer_is_invalid(session: AsyncSession, booking: BookingWorkshop) -> None:
    assert await press(session, uuid4()) == InvalidOffer()


async def test_offer_of_another_chat_is_invalid(session: AsyncSession, booking: BookingWorkshop, offer: Offer) -> None:
    assert await press(session, offer.id, chat=booking.other_chat) == InvalidOffer()
    assert await appointments(session) == []


@pytest.mark.parametrize("index", [-1, 4])
async def test_position_out_of_range_is_invalid(session: AsyncSession, offer: Offer, index: int) -> None:
    assert await press(session, offer.id, index) == InvalidOffer()
    assert await appointments(session) == []


async def test_now_without_zone_is_rejected(session: AsyncSession, offer: Offer) -> None:
    with pytest.raises(ValueError, match="zona horaria"):
        await press(session, offer.id, now=PRESSED.replace(tzinfo=None))
    assert await appointments(session) == []


async def test_two_active_mechanics_are_an_error(session: AsyncSession, offer: Offer) -> None:
    await save(session, Mechanic(name="Otro", telegram_chat_id="mech-2"))

    with pytest.raises(ActiveMechanicError):
        await press(session, offer.id)
    assert await appointments(session) == []


# --- expiry --------------------------------------------------------------------


async def test_just_before_expiring_is_confirmed(session: AsyncSession, offer: Offer) -> None:
    assert isinstance(await press(session, offer.id, now=at(11, 8, 14, 59)), Confirmed)


async def test_at_the_instant_of_expiring_is_expired(session: AsyncSession, offer: Offer) -> None:
    assert await press(session, offer.id, now=at(11, 8, 15)) == OfferExpired()
    assert await appointments(session) == []


async def test_an_older_offer_still_works(session: AsyncSession, booking: BookingWorkshop, offer: Offer) -> None:
    await offer_for(session, booking, now=NOW + timedelta(minutes=2))

    assert isinstance(await press(session, offer.id), Confirmed)


async def test_expiry_is_15_real_minutes_when_the_clocks_go_back(session: AsyncSession, booking: BookingWorkshop) -> None:
    # 2:50 of 31 October happens twice; this is the first one, 00:50 UTC.
    offer = await offer_for(session, booking, now=at(31, 2, 50, month=10))

    assert offer.expires_at.astimezone(UTC) == datetime(2027, 10, 31, 1, 5, tzinfo=UTC)
    assert await press(session, offer.id, now=datetime(2027, 10, 31, 1, 5, tzinfo=UTC)) == OfferExpired()
    assert isinstance(await press(session, offer.id, now=datetime(2027, 10, 31, 1, 4, 59, tzinfo=UTC)), Confirmed)


# --- pressing again ------------------------------------------------------------


async def test_double_press_returns_the_same_appointment(session: AsyncSession, offer: Offer) -> None:
    first = await press(session, offer.id)
    second = await press(session, offer.id)

    assert (first.created, second.created) == (True, False)
    assert second == replace(first, created=False)
    assert len(await appointments(session)) == 1


async def test_another_button_later_returns_the_original_appointment(session: AsyncSession, offer: Offer) -> None:
    first = await press(session, offer.id)

    assert await press(session, offer.id, 1, now=at(11, 9)) == replace(first, created=False)
    assert len(await appointments(session)) == 1


async def test_cancelled_appointment_makes_the_offer_expired(session: AsyncSession, offer: Offer) -> None:
    await press(session, offer.id)
    await session.execute(update(Appointment).values(status="cancelled"))
    await session.commit()

    assert await press(session, offer.id) == OfferExpired()
    assert len(await appointments(session)) == 1


# --- the slot is taken ---------------------------------------------------------


@pytest.mark.parametrize("added", ["appointment", "block", "closure"])
async def test_slot_taken_after_the_offer(session: AsyncSession, booking: BookingWorkshop, offer: Offer, added: str) -> None:
    rows = {
        "appointment": booking.appointment(at(11, 10), at(11, 11), customer_id=booking.other_customer_id),
        "block": booking.block(at(11, 10), at(11, 11)),
        "closure": WorkshopClosure(day=NOW.date()),
    }
    await save(session, rows[added])
    before = len(await appointments(session))

    assert await press(session, offer.id) == SlotTaken()
    assert len(await appointments(session)) == before
    assert await consumed_at(session, offer) is None


async def test_another_button_works_after_slot_taken(session: AsyncSession, booking: BookingWorkshop, offer: Offer) -> None:
    await save(session, booking.block(at(11, 9), at(11, 10)))
    await press(session, offer.id)

    result = await press(session, offer.id, 1)

    assert isinstance(result, Confirmed)
    assert result.slot == offer.slots[1]


# --- one pending appointment per service ----------------------------------------


async def test_pending_appointment_of_the_same_service(session: AsyncSession, booking: BookingWorkshop, offer: Offer) -> None:
    thursday = booking.appointment(at(14, 9), at(14, 10, 30))
    await save(session, thursday)

    result = await press(session, offer.id)

    assert result == AlreadyBooked(thursday.id, TimeSlot(start=at(14, 9), duration=timedelta(minutes=90)))
    assert len(await appointments(session)) == 1
    assert await consumed_at(session, offer) is None


async def test_already_booked_wins_over_slot_taken(session: AsyncSession, booking: BookingWorkshop, offer: Offer) -> None:
    await save(session, booking.appointment(at(11, 9), at(11, 10, 30)))

    assert isinstance(await press(session, offer.id), AlreadyBooked)


async def test_appointment_starting_right_now_is_pending(session: AsyncSession, booking: BookingWorkshop, offer: Offer) -> None:
    await save(session, booking.appointment(PRESSED, at(11, 9)))

    assert isinstance(await press(session, offer.id), AlreadyBooked)


async def test_pending_appointment_of_another_service(session: AsyncSession, booking: BookingWorkshop, offer: Offer) -> None:
    await save(session, booking.appointment(at(14, 9), at(14, 10), service_type="oil_change"))

    assert isinstance(await press(session, offer.id), Confirmed)


async def test_past_and_cancelled_appointments_do_not_count(session: AsyncSession, booking: BookingWorkshop, offer: Offer) -> None:
    await save(session, booking.appointment(at(4, 9), at(4, 10, 30)), booking.appointment(at(14, 9), at(14, 10, 30), status="cancelled"))

    assert isinstance(await press(session, offer.id), Confirmed)


# --- the safety net ------------------------------------------------------------


async def test_add_if_free_returns_none_on_overlap_and_keeps_the_session_usable(session: AsyncSession, booking: BookingWorkshop) -> None:
    await save(session, booking.appointment(at(11, 9), at(11, 10)))
    repository = AppointmentRepository(session)
    values = {"mechanic_id": booking.mechanic_id, "customer_id": booking.other_customer_id, "service": ServiceType.BRAKES, "urgency": Urgency.LOW}

    async with session.begin():
        overlapping = TimeSlot(start=at(11, 9, 30), duration=timedelta(minutes=90))
        assert await repository.add_if_free(**values, slot=overlapping, idempotency_key="offer:a") is None
        assert await session.scalar(select(func.count()).select_from(Appointment)) == 1


async def test_add_if_free_raises_any_other_database_error(session: AsyncSession, booking: BookingWorkshop) -> None:
    await save(session, booking.appointment(at(11, 9), at(11, 10), idempotency_key="offer:a"))
    repository = AppointmentRepository(session)
    free = TimeSlot(start=at(12, 9), duration=timedelta(minutes=90))

    with pytest.raises(IntegrityError):
        async with session.begin():
            await repository.add_if_free(
                mechanic_id=booking.mechanic_id,
                customer_id=booking.other_customer_id,
                service=ServiceType.BRAKES,
                urgency=Urgency.LOW,
                slot=free,
                idempotency_key="offer:a",
            )
