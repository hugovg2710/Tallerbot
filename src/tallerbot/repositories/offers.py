"""Queries about booking offers."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from tallerbot.db.models import BookingOffer
from tallerbot.domain.enums import ServiceType, Urgency
from tallerbot.domain.models import StoredOffer, TimeSlot
from tallerbot.repositories.local_time import WORKSHOP_ZONE


def _stored_slot(data: object) -> TimeSlot:
    """Validate a slot read from JSON, with its start back in workshop time."""
    slot = TimeSlot.model_validate(data)
    return TimeSlot(start=slot.start.astimezone(WORKSHOP_ZONE), duration=slot.duration)


class OfferRepository:
    """Saves and reads booking offers."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, *, customer_id: int, chat_id: str, service: ServiceType, urgency: Urgency, slots: Sequence[TimeSlot], expires_at: datetime) -> UUID:
        """Save a new offer and return the id the database gave it."""
        offer = BookingOffer(
            customer_id=customer_id,
            chat_id=chat_id,
            service_type=service.value,
            urgency=urgency.value,
            slots=[slot.model_dump(mode="json") for slot in slots],
            expires_at=expires_at,
        )
        self._session.add(offer)
        await self._session.flush()
        return offer.id

    async def get_for_update(self, offer_id: UUID) -> StoredOffer | None:
        """The offer, with its row locked until the transaction ends.

        populate_existing: after waiting for the lock, the values must be the ones
        just read, not those the session may remember.
        """
        row = await self._session.scalar(select(BookingOffer).where(BookingOffer.id == offer_id).with_for_update().execution_options(populate_existing=True))
        if row is None:
            return None
        return StoredOffer(
            id=row.id,
            customer_id=row.customer_id,
            chat_id=row.chat_id,
            service=row.service_type,
            urgency=row.urgency,
            slots=tuple(_stored_slot(data) for data in row.slots),
            expires_at=row.expires_at,
            consumed_at=row.consumed_at,
        )

    async def mark_consumed(self, offer_id: UUID, when: datetime) -> None:
        """Record that the offer already became an appointment."""
        await self._session.execute(update(BookingOffer).where(BookingOffer.id == offer_id).values(consumed_at=when))
