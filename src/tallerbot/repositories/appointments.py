"""Queries about appointments."""

from datetime import datetime

from psycopg.errors import ExclusionViolation
from sqlalchemy import DateTime, func, select
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from tallerbot.db.models import Appointment, ServiceTypeRow
from tallerbot.domain.enums import AppointmentStatus, ServiceType, Urgency
from tallerbot.domain.models import BookedAppointment, TimeSlot, UpcomingAppointment
from tallerbot.repositories.local_time import to_instant

# Explicit type: SQLAlchemy would assume lower() returns a range, like its argument.
_starts_at = func.lower(Appointment.period, type_=DateTime(timezone=True))


def _booked(row: Appointment) -> BookedAppointment:
    return BookedAppointment(appointment_id=row.id, status=row.status, start=row.period.lower, end=row.period.upper)


class AppointmentRepository:
    """Reads and creates appointments."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def upcoming_for_customer(self, customer_id: int, now: datetime) -> list[UpcomingAppointment]:
        """Confirmed appointments of a customer that start at ``now`` or later, by start.

        ``now`` is a parameter so the result does not depend on the clock. An
        unknown customer has no appointments.
        """
        rows = await self._session.execute(
            select(Appointment.id, Appointment.period, ServiceTypeRow.name)
            .join(ServiceTypeRow, ServiceTypeRow.code == Appointment.service_type)
            .where(
                Appointment.customer_id == customer_id,
                Appointment.status == AppointmentStatus.CONFIRMED.value,
                _starts_at >= to_instant(now),
            )
            .order_by(_starts_at)
        )
        return [UpcomingAppointment(appointment_id=id_, start=period.lower, end=period.upper, service_name=name) for id_, period, name in rows]

    async def by_idempotency_key(self, key: str) -> BookedAppointment | None:
        """The appointment created with ``key``, in any status."""
        row = await self._session.scalar(select(Appointment).where(Appointment.idempotency_key == key).execution_options(populate_existing=True))
        return None if row is None else _booked(row)

    async def pending_for_service(self, customer_id: int, service: ServiceType, now: datetime) -> BookedAppointment | None:
        """The next confirmed appointment of a customer for ``service`` that starts at ``now`` or later."""
        row = await self._session.scalar(
            select(Appointment)
            .where(
                Appointment.customer_id == customer_id,
                Appointment.service_type == service.value,
                Appointment.status == AppointmentStatus.CONFIRMED.value,
                _starts_at >= to_instant(now),
            )
            .order_by(_starts_at)
            .limit(1)
            .execution_options(populate_existing=True)
        )
        return None if row is None else _booked(row)

    async def add_if_free(self, *, mechanic_id: int, customer_id: int, service: ServiceType, urgency: Urgency, slot: TimeSlot, idempotency_key: str) -> int | None:
        """Create a confirmed appointment, or return ``None`` if it overlaps another one.

        The insert goes in a savepoint, so a rejection undoes only the insert and
        the transaction stays usable. Any other database error is raised.
        """
        row = Appointment(
            mechanic_id=mechanic_id,
            customer_id=customer_id,
            service_type=service.value,
            urgency=urgency.value,
            period=Range(slot.start, slot.end, bounds="[)"),
            idempotency_key=idempotency_key,
        )
        try:
            async with self._session.begin_nested():
                self._session.add(row)
                await self._session.flush()
        except IntegrityError as error:
            if isinstance(error.orig, ExclusionViolation):
                return None
            raise
        return row.id
