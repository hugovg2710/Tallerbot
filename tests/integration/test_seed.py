from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest
from database_support import alembic, connect
from pydantic import SecretStr, TypeAdapter
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import Range

from data.synthetic.seed import MARK, closures_for, run, seed
from tallerbot.db.config import DatabaseSettings
from tallerbot.db.errors import ConfigurationError
from tallerbot.db.models import AgendaBlock, Appointment, Base, Customer, Mechanic, ServiceTypeRow, Vehicle, WorkingHours, WorkshopClosure
from tallerbot.domain.models import OptionalPlate

MADRID = ZoneInfo("Europe/Madrid")
REFERENCE = date(2026, 12, 3)


async def count(session, model) -> int:
    return await session.scalar(select(func.count()).select_from(model))


async def counts(session) -> dict[str, int]:
    return {name: await count(session, table) for name, table in Base.metadata.tables.items()}


async def window_appointments(session) -> list[Appointment]:
    """Seeded appointments, without the fixed ones of the clock changes."""
    seeded = Appointment.idempotency_key.startswith(MARK) & ~Appointment.idempotency_key.startswith(f"{MARK}clock-change")
    return list(await session.scalars(select(Appointment).where(seeded)))


async def snapshot(session) -> list[list[tuple]]:
    """Every seeded value except ids and creation dates; references are shown by their natural key."""
    queries = [
        select(Mechanic.name, Mechanic.telegram_chat_id, Mechanic.active),
        select(WorkingHours.weekday, WorkingHours.start_time, WorkingHours.end_time),
        select(WorkshopClosure.day, WorkshopClosure.reason),
        select(ServiceTypeRow.code, ServiceTypeRow.name, ServiceTypeRow.duration_minutes),
        select(Customer.name, Customer.telegram_chat_id, Customer.phone),
        select(Vehicle.plate, Vehicle.make, Vehicle.model, Customer.telegram_chat_id).join(Customer, Customer.id == Vehicle.customer_id),
        select(AgendaBlock.period, AgendaBlock.reason),
        select(Appointment.idempotency_key, Appointment.period, Appointment.status, Appointment.service_type, Appointment.urgency, Appointment.summary, Customer.telegram_chat_id, Vehicle.plate)
        .join(Customer, Customer.id == Appointment.customer_id)
        .join(Vehicle, Vehicle.id == Appointment.vehicle_id),
    ]
    return [sorted((tuple(row) for row in await session.execute(query)), key=str) for query in queries]


# --- content ------------------------------------------------------------------


async def test_seed_creates_the_whole_workshop(session) -> None:
    await seed(session, REFERENCE)
    assert await count(session, Mechanic) == 1
    assert await count(session, WorkingHours) == 10
    assert await count(session, ServiceTypeRow) == 12
    assert await count(session, Customer) == 20
    assert await session.scalar(select(func.count(Vehicle.customer_id.distinct()))) == 20
    assert 25 <= len(await window_appointments(session)) <= 35


@pytest.mark.parametrize(("reference", "holiday"), [(REFERENCE, date(2026, 12, 8)), (date(2026, 12, 24), date(2027, 1, 1))], ids=["december", "across-new-year"])
async def test_appointments_fall_on_working_days_and_hours(session, reference, holiday) -> None:
    await seed(session, reference)
    closed = set(await session.scalars(select(WorkshopClosure.day)))
    assert holiday in closed
    appointments = await window_appointments(session)
    assert appointments
    for appointment in appointments:
        start, end = appointment.period.lower.astimezone(MADRID), appointment.period.upper.astimezone(MADRID)
        assert reference < start.date() <= reference + timedelta(days=14)
        assert start.weekday() < 5
        assert start.date() not in closed
        assert (time(9) <= start.time() and end.time() <= time(14)) or (time(16) <= start.time() and end.time() <= time(19))


async def test_formats_are_valid_plates_and_fictitious_contacts(session) -> None:
    await seed(session, REFERENCE)
    for plate in await session.scalars(select(Vehicle.plate)):
        assert TypeAdapter(OptionalPlate).validate_python(plate) == plate
    for phone, chat in await session.execute(select(Customer.phone, Customer.telegram_chat_id)):
        assert phone.startswith("000 000 ")
        assert not chat.lstrip("-").isdigit()


@pytest.mark.parametrize("year", [2026, 2030])
async def test_closures_follow_the_year_of_the_reference_date(session, year) -> None:
    await seed(session, date(year, 5, 4))
    closed = set(await session.scalars(select(WorkshopClosure.day)))
    # 23 April is the regional holiday: it proves that the calendar is the one of Castilla y León.
    assert {date(year, 1, 1), date(year, 4, 23), date(year, 6, 24), date(year, 10, 5), date(year, 12, 25)} <= closed


def test_holiday_on_sunday_moves_to_monday() -> None:
    assert date(2033, 12, 25).weekday() == 6
    assert date(2033, 12, 26) in closures_for({2033})


@pytest.mark.parametrize(("day", "real_hours"), [(date(2027, 3, 28), 1), (date(2027, 10, 31), 3)])
async def test_clock_changes_have_a_block_and_the_next_appointment(session, day, real_hours) -> None:
    await seed(session, REFERENCE)
    start, middle, end = (datetime.combine(day, time(hour, 30), tzinfo=MADRID).astimezone(UTC) for hour in (1, 3, 4))
    [block] = [b for b in await session.scalars(select(AgendaBlock)) if b.period.lower.astimezone(UTC) == start]
    assert block.period.upper.astimezone(UTC) == middle
    assert middle - start == timedelta(hours=real_hours)
    appointment = await session.scalar(select(Appointment).where(Appointment.idempotency_key == f"{MARK}clock-change-{day}"))
    assert (appointment.period.lower.astimezone(UTC), appointment.period.upper.astimezone(UTC)) == (middle, end)


# --- repeatability ------------------------------------------------------------


async def test_same_reference_date_gives_the_same_data(session) -> None:
    first_run = await session.begin_nested()
    await seed(session, REFERENCE)
    first = await snapshot(session)
    await first_run.rollback()
    assert await count(session, Customer) == 0
    await seed(session, REFERENCE)
    assert await snapshot(session) == first


async def test_running_twice_does_not_duplicate(session) -> None:
    await seed(session, REFERENCE)
    before = await counts(session)
    await seed(session, REFERENCE)
    assert await counts(session) == before


async def test_another_date_replaces_only_the_seeded_rows(session, workshop) -> None:
    real = workshop.appointment(datetime(2026, 12, 4, 10, tzinfo=MADRID), datetime(2026, 12, 4, 11, tzinfo=MADRID), idempotency_key="offer-1:slot-0")
    real_block = AgendaBlock(mechanic_id=workshop.mechanic_id, period=Range(datetime(2026, 12, 4, 12, tzinfo=MADRID), datetime(2026, 12, 4, 13, tzinfo=MADRID), bounds="[)"), reason="Médico")
    session.add_all([real, real_block])
    await session.flush()
    await seed(session, REFERENCE)
    later = REFERENCE + timedelta(days=7)
    await seed(session, later)
    replaced = await window_appointments(session)
    assert replaced
    assert all(a.period.lower.astimezone(MADRID).date() > later for a in replaced)
    assert await session.scalar(select(Appointment.id).where(Appointment.idempotency_key == "offer-1:slot-0")) == real.id
    assert await session.scalar(select(AgendaBlock.id).where(AgendaBlock.reason == "Médico")) == real_block.id


async def test_slot_taken_by_a_real_appointment_is_respected(session) -> None:
    await seed(session, REFERENCE)
    # Without its mark, this appointment is a real one sitting where the next run would put its own.
    real = (await window_appointments(session))[0]
    real.idempotency_key = None
    await session.flush()
    real_id, period = real.id, real.period
    await seed(session, REFERENCE)
    assert await session.scalar(select(Appointment.period).where(Appointment.id == real_id)) == period
    seeded = await window_appointments(session)
    assert seeded
    assert not any(a.period.overlaps(period) for a in seeded)


async def test_weekly_hours_edited_by_hand_are_reset(session) -> None:
    await seed(session, REFERENCE)
    mechanic_id = await session.scalar(select(Mechanic.id))
    session.add(WorkingHours(mechanic_id=mechanic_id, weekday=5, start_time=time(9), end_time=time(13)))
    await session.flush()
    await seed(session, REFERENCE)
    assert set(await session.scalars(select(WorkingHours.weekday))) == {0, 1, 2, 3, 4}


# --- safety -------------------------------------------------------------------


async def test_remote_database_is_refused_without_showing_the_url() -> None:
    settings = DatabaseSettings(url=SecretStr("postgresql+psycopg://user:synthetic-pass@db.example.com/tallerbot"))
    with pytest.raises(ConfigurationError) as error:
        await run(settings, REFERENCE)
    assert "synthetic-pass" not in str(error.value)
    assert "db.example.com" not in str(error.value)


async def test_local_database_is_seeded_and_committed(empty_database) -> None:
    alembic(empty_database, "upgrade", "head")
    await run(empty_database, REFERENCE)
    with connect(empty_database) as connection:
        assert connection.execute("SELECT count(*) FROM customers").fetchone() == (20,)
