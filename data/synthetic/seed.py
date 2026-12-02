"""Synthetic data: a made-up workshop in León with a two-week agenda.

Run it with: uv run --env-file .env python data/synthetic/seed.py
It can be repeated: it resets the mechanic's weekly hours and replaces the
appointments and blocks marked ``seed:``. It never touches other appointments.
"""

import argparse
import asyncio
from datetime import date, datetime, time, timedelta
from random import Random

import holidays
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import Range, insert
from sqlalchemy.ext.asyncio import AsyncSession

from tallerbot.db.config import DatabaseSettings, load_database_settings
from tallerbot.db.errors import ConfigurationError
from tallerbot.db.models import AgendaBlock, Appointment, Customer, Mechanic, ServiceTypeRow, Vehicle, WorkingHours, WorkshopClosure
from tallerbot.db.session import create_engine, create_session_factory
from tallerbot.domain import SERVICE_CATALOG, ServiceType, Urgency
from tallerbot.repositories import AgendaRepository
from tallerbot.repositories.local_time import WORKSHOP_ZONE

MARK = "seed:"
RANDOM_SEED = 2026
WINDOW_DAYS = 14
TARGET_APPOINTMENTS = 30
STEP = timedelta(minutes=30)
OTHER_DURATION = timedelta(minutes=60)  # the catalog gives no duration to "other"

MECHANIC_NAME = "Nicanor Tornillo"
MECHANIC_CHAT = "seed-mechanic-001"
SHIFTS = [(time(9), time(14)), (time(16), time(19))]

# Made-up names: review them here.
CUSTOMER_NAMES = [
    "Aurelia Bujía",
    "Benigno Llanta",
    "Casilda Radiador",
    "Demetrio Biela",
    "Eufemia Retrovisor",
    "Fulgencio Pistón",
    "Genoveva Embrague",
    "Hermógenes Cigüeñal",
    "Iluminada Faro",
    "Jacinto Parachoques",
    "Leocadia Volante",
    "Melquíades Freno",
    "Nicolasa Guantera",
    "Onésimo Carburador",
    "Petronila Intermitente",
    "Quirino Amortiguador",
    "Rogelia Maletero",
    "Saturnino Escape",
    "Teodora Neumático",
    "Venancio Alternador",
]
CARS = [("Seat", "Ibiza"), ("Renault", "Clio"), ("Opel", "Corsa"), ("Citroën", "C4"), ("Ford", "Focus"), ("Dacia", "Sandero")]
PLATE_LETTERS = "BCDFGHJKLMNPRSTVWXYZ"

# Local holidays of the city of León, which the library does not include.
LEON_HOLIDAYS = {(6, 24): "San Juan", (10, 5): "San Froilán"}

# Nights on which the clocks change: the hard case for the availability engine.
CLOCK_CHANGES = [date(2027, 3, 28), date(2027, 10, 31)]


def _at(day: date, hour: time) -> datetime:
    """Workshop-local time of a day, with its zone."""
    return datetime.combine(day, hour, tzinfo=WORKSHOP_ZONE)


def _period(start: datetime, end: datetime) -> Range[datetime]:
    return Range(start, end, bounds="[)")


# --- base data ----------------------------------------------------------------


async def _seed_catalog(session: AsyncSession) -> None:
    rows = [{"code": code.value, "name": info.name, "duration_minutes": None if info.duration is None else int(info.duration.total_seconds() // 60)} for code, info in SERVICE_CATALOG.items()]
    await session.execute(insert(ServiceTypeRow).values(rows).on_conflict_do_nothing(index_elements=["code"]))


async def _seed_mechanic(session: AsyncSession) -> int:
    """Create the mechanic and reset the weekly hours (Monday to Friday). Return the id."""
    await session.execute(insert(Mechanic).values(name=MECHANIC_NAME, telegram_chat_id=MECHANIC_CHAT).on_conflict_do_nothing(index_elements=["telegram_chat_id"]))
    mechanic_id = (await session.scalars(select(Mechanic.id).where(Mechanic.telegram_chat_id == MECHANIC_CHAT))).one()
    await session.execute(delete(WorkingHours).where(WorkingHours.mechanic_id == mechanic_id))
    session.add_all([WorkingHours(mechanic_id=mechanic_id, weekday=weekday, start_time=start, end_time=end) for weekday in range(5) for start, end in SHIFTS])
    await session.flush()
    return mechanic_id


async def _seed_customers(session: AsyncSession) -> list[tuple[int, int | None]]:
    """Create the customers and their vehicles. Return (customer id, vehicle id) pairs in a fixed order."""
    rng = Random(RANDOM_SEED)
    chats = [f"seed-chat-{n:03d}" for n in range(1, len(CUSTOMER_NAMES) + 1)]
    customers = [{"name": name, "telegram_chat_id": chat, "phone": f"000 000 {n:03d}"} for n, (name, chat) in enumerate(zip(CUSTOMER_NAMES, chats, strict=True), start=1)]
    await session.execute(insert(Customer).values(customers).on_conflict_do_nothing(index_elements=["telegram_chat_id"]))
    found = await session.execute(select(Customer.telegram_chat_id, Customer.id).where(Customer.telegram_chat_id.in_(chats)))
    ids = {chat: customer_id for chat, customer_id in found}

    vehicles: dict[str, dict] = {}
    for n, chat in enumerate(chats):
        for _ in range(2 if n % 5 == 0 else 1):  # one customer in five has two cars
            plate = f"{rng.randrange(10_000):04d}{''.join(rng.choices(PLATE_LETTERS, k=3))}"
            make, model = rng.choice(CARS)
            vehicles[plate] = {"customer_id": ids[chat], "plate": plate, "make": make, "model": model}
    await session.execute(insert(Vehicle).values(list(vehicles.values())).on_conflict_do_nothing(index_elements=["plate"]))
    found = await session.execute(select(Vehicle.plate, Vehicle.customer_id, Vehicle.id).where(Vehicle.plate.in_(list(vehicles))))
    vehicle_ids = {(plate, customer_id): vehicle_id for plate, customer_id, vehicle_id in found}
    return [(row["customer_id"], vehicle_ids.get((plate, row["customer_id"]))) for plate, row in vehicles.items()]


# --- closures -----------------------------------------------------------------


def closures_for(years: set[int]) -> dict[date, str]:
    """Holidays of Castilla y León plus the two local ones of León."""
    closures = dict(holidays.country_holidays("ES", subdiv="CL", years=sorted(years)).items())
    for year in years:
        for (month, day), name in LEON_HOLIDAYS.items():
            closures.setdefault(date(year, month, day), name)
    return closures


async def _seed_closures(session: AsyncSession, reference_date: date) -> None:
    years = {reference_date.year, (reference_date + timedelta(days=WINDOW_DAYS)).year}
    rows = [{"day": day, "reason": reason} for day, reason in closures_for(years).items()]
    await session.execute(insert(WorkshopClosure).values(rows).on_conflict_do_nothing(index_elements=["day"]))


# --- appointments and blocks --------------------------------------------------


async def _delete_seeded(session: AsyncSession) -> None:
    """Remove only what a previous run created."""
    await session.execute(delete(Appointment).where(Appointment.idempotency_key.startswith(MARK)))
    await session.execute(delete(AgendaBlock).where(AgendaBlock.reason.startswith(MARK)))


async def _seed_clock_changes(session: AsyncSession, mechanic_id: int, customer: tuple[int, int | None]) -> None:
    """A block and the appointment that follows it, on each night the clocks change."""
    for day in CLOCK_CHANGES:
        block_start, block_end, appointment_end = (_at(day, time(hour, 30)) for hour in (1, 3, 4))
        session.add(AgendaBlock(mechanic_id=mechanic_id, period=_period(block_start, block_end), reason=f"{MARK} cambio de hora"))
        values = {
            "mechanic_id": mechanic_id,
            "customer_id": customer[0],
            "vehicle_id": customer[1],
            "service_type": ServiceType.DIAGNOSIS.value,
            "period": _period(block_end, appointment_end),
            "urgency": Urgency.LOW.value,
            "summary": "Cita de ejemplo en el cambio de hora",
            "idempotency_key": f"{MARK}clock-change-{day}",
        }
        # Without a target it also covers the exclusion: a real appointment there wins.
        await session.execute(insert(Appointment).values(values).on_conflict_do_nothing())
    await session.flush()


async def _seed_appointments(session: AsyncSession, mechanic_id: int, customers: list[tuple[int, int | None]], reference_date: date) -> None:
    """Spread the appointments over free slots of the 14 days after the reference date."""
    rng = Random(f"{RANDOM_SEED}-{reference_date}")
    days = [reference_date + timedelta(days=n) for n in range(1, WINDOW_DAYS + 1)]
    closed = set(await session.scalars(select(WorkshopClosure.day).where(WorkshopClosure.day.in_(days))))
    busy = await AgendaRepository(session).busy_periods(mechanic_id, _at(days[0], time.min), _at(days[-1] + timedelta(days=1), time.min))
    taken = [(period.start, period.end) for period in busy]

    candidates = []
    for day in days:
        if day.weekday() >= 5 or day in closed:
            continue
        for shift_start, shift_end in SHIFTS:
            start, limit = _at(day, shift_start), _at(day, shift_end)
            while start < limit:
                candidates.append((start, limit))
                start += STEP
    rng.shuffle(candidates)

    created = 0
    for start, limit in candidates:
        if created == TARGET_APPOINTMENTS:
            break
        service = rng.choice(list(ServiceType))
        end = start + (SERVICE_CATALOG[service].duration or OTHER_DURATION)
        if end > limit or any(start < other_end and other_start < end for other_start, other_end in taken):
            continue
        taken.append((start, end))
        created += 1
        customer_id, vehicle_id = rng.choice(customers)
        session.add(
            Appointment(
                mechanic_id=mechanic_id,
                customer_id=customer_id,
                vehicle_id=vehicle_id,
                service_type=service.value,
                period=_period(start, end),
                urgency=rng.choice(list(Urgency)).value,
                summary=f"Cita de ejemplo: {SERVICE_CATALOG[service].name}",
                idempotency_key=f"{MARK}{created:02d}",
            )
        )
    await session.flush()


# --- entry points -------------------------------------------------------------


async def seed(session: AsyncSession, reference_date: date) -> None:
    """Write the synthetic data. It does not commit: the caller does."""
    await _seed_catalog(session)
    mechanic_id = await _seed_mechanic(session)
    customers = await _seed_customers(session)
    await _seed_closures(session, reference_date)
    await _delete_seeded(session)
    await _seed_clock_changes(session, mechanic_id, customers[0])
    await _seed_appointments(session, mechanic_id, customers, reference_date)


async def run(settings: DatabaseSettings, reference_date: date) -> None:
    """Seed a local database and commit. Any other server is refused before connecting."""
    if not settings.is_local:
        raise ConfigurationError("la semilla solo se ejecuta contra una base de datos local (localhost)")
    engine = create_engine(settings)
    try:
        async with create_session_factory(engine)() as session:
            await seed(session, reference_date)
            await session.commit()
    finally:
        await engine.dispose()


def main() -> None:
    """Command line: --reference-date YYYY-MM-DD (today in the workshop by default)."""
    parser = argparse.ArgumentParser(description="Carga los datos sintéticos en la base local.")
    parser.add_argument("--reference-date", type=date.fromisoformat, default=datetime.now(WORKSHOP_ZONE).date())
    reference_date = parser.parse_args().reference_date
    asyncio.run(run(load_database_settings(), reference_date))
    print(f"Semilla cargada con fecha de referencia {reference_date}")


if __name__ == "__main__":
    main()
