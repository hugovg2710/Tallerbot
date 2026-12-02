"""Queries about appointments."""

from datetime import datetime

from sqlalchemy import DateTime, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from tallerbot.db.models import Appointment, ServiceTypeRow
from tallerbot.domain.enums import AppointmentStatus
from tallerbot.domain.models import UpcomingAppointment
from tallerbot.repositories.local_time import to_instant


class AppointmentRepository:
    """Reads appointments."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def upcoming_for_customer(self, customer_id: int, now: datetime) -> list[UpcomingAppointment]:
        """Confirmed appointments of a customer that start at ``now`` or later, by start.

        ``now`` is a parameter so the result does not depend on the clock. An
        unknown customer has no appointments.
        """
        # Explicit type: SQLAlchemy would assume lower() returns a range, like its argument.
        starts_at = func.lower(Appointment.period, type_=DateTime(timezone=True))
        rows = await self._session.execute(
            select(Appointment.id, Appointment.period, ServiceTypeRow.name)
            .join(ServiceTypeRow, ServiceTypeRow.code == Appointment.service_type)
            .where(
                Appointment.customer_id == customer_id,
                Appointment.status == AppointmentStatus.CONFIRMED.value,
                starts_at >= to_instant(now),
            )
            .order_by(starts_at)
        )
        return [UpcomingAppointment(appointment_id=id_, start=period.lower, end=period.upper, service_name=name) for id_, period, name in rows]
