"""Queries about a mechanic's agenda."""

from datetime import UTC, date, datetime

from sqlalchemy import func, literal, select, union_all
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.ext.asyncio import AsyncSession

from tallerbot.db.errors import ActiveMechanicError, InvalidIntervalError
from tallerbot.db.models import AgendaBlock, Appointment, Mechanic, WorkingHours, WorkshopClosure
from tallerbot.domain.enums import AppointmentStatus, BusyKind
from tallerbot.domain.models import BusyPeriod
from tallerbot.repositories.local_time import to_instant
from tallerbot.scheduling.availability import WorkingWindow


class AgendaRepository:
    """Reads the agenda of the mechanics."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def active_mechanic_id(self, *, lock: bool = False) -> int:
        """Id of the only active mechanic.

        With ``lock``, their row stays locked until the transaction ends: it is the
        turn that makes bookings happen one at a time. Raises ``ActiveMechanicError``
        if there is not exactly one.
        """
        query = select(Mechanic.id).where(Mechanic.active).order_by(Mechanic.id)
        if lock:
            query = query.with_for_update()
        ids = (await self._session.scalars(query)).all()
        if len(ids) != 1:
            raise ActiveMechanicError(f"se necesita exactamente un mecánico activo y hay {len(ids)}")
        return ids[0]

    async def working_hours(self, mechanic_id: int) -> list[WorkingWindow]:
        """The weekly working stretches of a mechanic."""
        rows = await self._session.execute(select(WorkingHours.weekday, WorkingHours.start_time, WorkingHours.end_time).where(WorkingHours.mechanic_id == mechanic_id))
        return [WorkingWindow(weekday=weekday, start=start, end=end) for weekday, start, end in rows]

    async def closed_days(self, first: date, last: date) -> set[date]:
        """Days between ``first`` and ``last``, both included, on which the workshop is closed."""
        days = await self._session.scalars(select(WorkshopClosure.day).where(WorkshopClosure.day.between(first, last)))
        return set(days)

    async def busy_periods(self, mechanic_id: int, start: datetime, end: datetime) -> list[BusyPeriod]:
        """Confirmed appointments and blocks that overlap [start, end), by start.

        Each one keeps its whole period, even if it begins before or ends after
        the interval. An unknown mechanic has no busy periods.
        """
        start, end = to_instant(start), to_instant(end)
        if start.astimezone(UTC) >= end.astimezone(UTC):
            raise InvalidIntervalError("el inicio del intervalo debe ser anterior al fin")
        interval = Range(start, end, bounds="[)")

        appointments = select(literal(BusyKind.APPOINTMENT.value).label("kind"), Appointment.period.label("period")).where(
            Appointment.mechanic_id == mechanic_id,
            Appointment.status == AppointmentStatus.CONFIRMED.value,
            Appointment.period.overlaps(interval),
        )
        blocks = select(literal(BusyKind.BLOCK.value).label("kind"), AgendaBlock.period.label("period")).where(
            AgendaBlock.mechanic_id == mechanic_id,
            AgendaBlock.period.overlaps(interval),
        )
        busy = union_all(appointments, blocks).subquery()
        rows = await self._session.execute(select(busy.c.kind, busy.c.period).order_by(func.lower(busy.c.period), busy.c.kind))
        return [BusyPeriod(kind=kind, start=period.lower, end=period.upper) for kind, period in rows]
