"""Base data of the booking tests: the workshop of the scenarios of the spec."""

from dataclasses import dataclass
from datetime import datetime, time
from zoneinfo import ZoneInfo

from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.ext.asyncio import AsyncSession

from tallerbot.db.models import AgendaBlock, Appointment, Customer, Mechanic, ServiceTypeRow, WorkingHours
from tallerbot.domain.catalog import SERVICE_CATALOG
from tallerbot.domain.enums import ServiceType, Urgency
from tallerbot.services.booking import Offer, create_offer

MADRID = ZoneInfo("Europe/Madrid")


def at(day: int, hour: int, minute: int = 0, second: int = 0, *, month: int = 1) -> datetime:
    """An instant of 2027 in workshop time (January by default)."""
    return datetime(2027, month, day, hour, minute, second, tzinfo=MADRID)


NOW = at(11, 8)  # a Monday


@dataclass(frozen=True)
class BookingWorkshop:
    """One active mechanic and two customers, with their chats."""

    mechanic_id: int
    customer_id: int
    other_customer_id: int
    chat: str = "cust-1"
    other_chat: str = "cust-2"

    def appointment(self, start: datetime, end: datetime, **changes) -> Appointment:
        """A confirmed brakes appointment of the first customer."""
        values = {
            "mechanic_id": self.mechanic_id,
            "customer_id": self.customer_id,
            "service_type": "brakes",
            "period": Range(start, end, bounds="[)"),
            "status": "confirmed",
            "urgency": "medium",
        }
        return Appointment(**(values | changes))

    def block(self, start: datetime, end: datetime) -> AgendaBlock:
        return AgendaBlock(mechanic_id=self.mechanic_id, period=Range(start, end, bounds="[)"))


async def seed_booking_workshop(session: AsyncSession) -> BookingWorkshop:
    """Monday to Friday, 9:00-14:00 and 16:00-19:00. It commits."""
    mechanic = Mechanic(name="Mecánico", telegram_chat_id="mech-1")
    customers = [Customer(name=f"Cliente {n}", telegram_chat_id=f"cust-{n}") for n in (1, 2)]
    services = []
    for service in (ServiceType.BRAKES, ServiceType.OIL_CHANGE, ServiceType.OTHER):
        info = SERVICE_CATALOG[service]
        minutes = None if info.duration is None else int(info.duration.total_seconds() // 60)
        services.append(ServiceTypeRow(code=service.value, name=info.name, duration_minutes=minutes))
    session.add_all([mechanic, *customers, *services])
    await session.flush()
    session.add_all(WorkingHours(mechanic_id=mechanic.id, weekday=weekday, start_time=start, end_time=end) for weekday in range(5) for start, end in ((time(9), time(14)), (time(16), time(19))))
    await session.commit()
    return BookingWorkshop(mechanic.id, customers[0].id, customers[1].id)


async def offer_for(session: AsyncSession, workshop: BookingWorkshop, **changes) -> Offer | None:
    """The offer of the scenarios: brakes, medium urgency, asked at ``NOW``."""
    values = {"customer_id": workshop.customer_id, "chat_id": workshop.chat, "service": ServiceType.BRAKES, "urgency": Urgency.MEDIUM, "now": NOW}
    return await create_offer(session, **(values | changes))


async def save(session: AsyncSession, *rows: object) -> None:
    """Add rows and commit, so the service finds the session idle."""
    session.add_all(rows)
    await session.commit()
