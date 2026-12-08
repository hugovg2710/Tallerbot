"""Booking: offer free slots to a customer and turn the chosen one into an appointment.

Each function owns its transaction: it takes a session with no work in progress,
and ``session.begin()`` commits on the way out or rolls back on an error. Either
way the row locks are released.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from tallerbot.domain.enums import AppointmentStatus, ServiceType, Urgency
from tallerbot.domain.models import BookedAppointment, TimeSlot
from tallerbot.repositories.agenda import AgendaRepository
from tallerbot.repositories.appointments import AppointmentRepository
from tallerbot.repositories.local_time import WORKSHOP_ZONE
from tallerbot.repositories.offers import OfferRepository
from tallerbot.scheduling.availability import MAX_WINDOW_DAYS
from tallerbot.scheduling.policy import find_offer_slots

OFFER_TTL = timedelta(minutes=15)


@dataclass(frozen=True)
class Offer:
    """Slots a customer can choose from, until ``expires_at``."""

    id: UUID
    slots: tuple[TimeSlot, ...]
    expires_at: datetime


@dataclass(frozen=True)
class Confirmed:
    """The appointment of this offer, created now or by an earlier press.

    Only ``created=True`` is news: the other party is notified once, not on every press.
    """

    appointment_id: int
    slot: TimeSlot
    created: bool


@dataclass(frozen=True)
class AlreadyBooked:
    """The customer already has a pending appointment for this service: this one."""

    appointment_id: int
    slot: TimeSlot


@dataclass(frozen=True)
class SlotTaken:
    """The slot is no longer free. The offer still works with another button."""


@dataclass(frozen=True)
class OfferExpired:
    """The offer is too old, or its appointment was cancelled."""


@dataclass(frozen=True)
class InvalidOffer:
    """No such offer in this chat, or no such position in it."""


# Someone getting there first is a normal answer, not an exception.
BookingResult = Confirmed | AlreadyBooked | SlotTaken | OfferExpired | InvalidOffer


def _slot_of(appointment: BookedAppointment) -> TimeSlot:
    return TimeSlot(start=appointment.start.astimezone(WORKSHOP_ZONE), duration=appointment.end.astimezone(UTC) - appointment.start.astimezone(UTC))


def _require_aware(now: datetime) -> None:
    if now.utcoffset() is None:
        raise ValueError("la hora actual debe llevar zona horaria")


async def create_offer(session: AsyncSession, *, customer_id: int, chat_id: str, service: ServiceType, urgency: Urgency, now: datetime) -> Offer | None:
    """Save an offer with the slots free for ``service``, or ``None`` if there are none.

    Offering does not reserve anything: the slot is checked again on confirmation.
    """
    _require_aware(now)
    async with session.begin():
        agenda = AgendaRepository(session)
        mechanic_id = await agenda.active_mechanic_id()
        # Everything the search may look at, including its widening.
        today = now.astimezone(WORKSHOP_ZONE).date()
        last_day = today + timedelta(days=MAX_WINDOW_DAYS - 1)
        end_of_last_day = datetime.combine(last_day + timedelta(days=1), time.min, tzinfo=WORKSHOP_ZONE)
        slots = find_offer_slots(
            urgency=urgency,
            service=service,
            now=now,
            working_hours=await agenda.working_hours(mechanic_id),
            closed_days=await agenda.closed_days(today, last_day),
            busy=await agenda.busy_periods(mechanic_id, now, end_of_last_day),
            tz=WORKSHOP_ZONE,
        )
        if not slots:
            return None
        # Added over UTC: 15 real minutes, also on the night the clocks change.
        expires_at = (now.astimezone(UTC) + OFFER_TTL).astimezone(WORKSHOP_ZONE)
        offer_id = await OfferRepository(session).add(customer_id=customer_id, chat_id=chat_id, service=service, urgency=urgency, slots=slots, expires_at=expires_at)
        return Offer(id=offer_id, slots=tuple(slots), expires_at=expires_at)


async def confirm_offer(session: AsyncSession, *, offer_id: UUID, slot_index: int, chat_id: str, now: datetime) -> BookingResult:
    """Book the slot at ``slot_index`` of an offer, as pressed from ``chat_id``.

    Pressing a used offer again returns its appointment instead of creating another.
    """
    _require_aware(now)
    async with session.begin():
        offers = OfferRepository(session)
        # First lock: two presses on the same offer go one after the other.
        offer = await offers.get_for_update(offer_id)
        # 0 <= ... : a negative index is valid in Python and would count from the end.
        if offer is None or offer.chat_id != chat_id or not 0 <= slot_index < len(offer.slots):
            return InvalidOffer()

        appointments = AppointmentRepository(session)
        idempotency_key = f"offer:{offer.id}"
        if offer.consumed_at is not None:
            booked = await appointments.by_idempotency_key(idempotency_key)
            if booked is None or booked.status is not AppointmentStatus.CONFIRMED:
                return OfferExpired()
            return Confirmed(booked.appointment_id, _slot_of(booked), created=False)
        if now.astimezone(UTC) >= offer.expires_at.astimezone(UTC):
            return OfferExpired()

        # Second lock, the turn: from here to the commit nobody else books with this
        # mechanic, so what is checked below is still true when inserting.
        agenda = AgendaRepository(session)
        mechanic_id = await agenda.active_mechanic_id(lock=True)

        pending = await appointments.pending_for_service(offer.customer_id, offer.service, now)
        if pending is not None:
            return AlreadyBooked(pending.appointment_id, _slot_of(pending))

        slot = offer.slots[slot_index]
        day = slot.start.date()
        if await agenda.closed_days(day, day) or await agenda.busy_periods(mechanic_id, slot.start, slot.end):
            return SlotTaken()

        appointment_id = await appointments.add_if_free(mechanic_id=mechanic_id, customer_id=offer.customer_id, service=offer.service, urgency=offer.urgency, slot=slot, idempotency_key=idempotency_key)
        if appointment_id is None:  # the exclusion constraint, as a safety net
            return SlotTaken()
        await offers.mark_consumed(offer.id, now)
        return Confirmed(appointment_id, slot, created=True)
