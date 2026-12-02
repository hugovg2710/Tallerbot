from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy.dialects.postgresql import Range

from tallerbot.db.errors import AmbiguousLocalTimeError, InvalidIntervalError, NonexistentLocalTimeError
from tallerbot.db.models import AgendaBlock
from tallerbot.repositories import AgendaRepository, AppointmentRepository
from tallerbot.repositories.local_time import to_instant

MADRID = ZoneInfo("Europe/Madrid")


def at(hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, 3, hour, minute, tzinfo=MADRID)


def block(mechanic_id: int, start: datetime, end: datetime) -> AgendaBlock:
    return AgendaBlock(mechanic_id=mechanic_id, period=Range(start, end, bounds="[)"))


# --- times without zone -------------------------------------------------------


def test_time_without_zone_is_workshop_time() -> None:
    assert to_instant(datetime(2026, 12, 3, 10, 0)).astimezone(UTC) == datetime(2026, 12, 3, 9, 0, tzinfo=UTC)


def test_time_with_zone_is_not_changed() -> None:
    value = datetime(2027, 3, 28, 2, 30, tzinfo=UTC)
    assert to_instant(value) is value


def test_skipped_local_time_is_rejected() -> None:
    with pytest.raises(NonexistentLocalTimeError):
        to_instant(datetime(2027, 3, 28, 2, 30))


def test_repeated_local_time_is_rejected() -> None:
    with pytest.raises(AmbiguousLocalTimeError):
        to_instant(datetime(2027, 10, 31, 2, 30))


# --- busy_periods -------------------------------------------------------------


async def test_busy_periods_mixes_appointments_and_blocks_by_start(session, workshop) -> None:
    session.add_all(
        [
            workshop.appointment(at(12), at(13)),
            workshop.appointment(at(11), at(12), status="cancelled"),
            workshop.appointment(at(17), at(18)),
            block(workshop.mechanic_id, at(10), at(11)),
        ]
    )
    await session.flush()
    periods = await AgendaRepository(session).busy_periods(workshop.mechanic_id, at(9), at(14))
    assert [(p.kind.value, p.start, p.end) for p in periods] == [("block", at(10), at(11)), ("appointment", at(12), at(13))]


async def test_busy_periods_ignores_other_mechanics(session, workshop) -> None:
    session.add_all(
        [
            workshop.appointment(at(10), at(11), mechanic_id=workshop.other_mechanic_id),
            block(workshop.other_mechanic_id, at(12), at(13)),
        ]
    )
    await session.flush()
    assert await AgendaRepository(session).busy_periods(workshop.mechanic_id, at(9), at(14)) == []


async def test_busy_periods_at_the_edges_of_the_interval(session, workshop) -> None:
    session.add_all(
        [
            workshop.appointment(at(8), at(9)),  # ends where the interval starts: out
            workshop.appointment(at(9, 30), at(10, 30), mechanic_id=workshop.other_mechanic_id),
            workshop.appointment(at(12), at(13)),  # starts where the interval ends: out
        ]
    )
    await session.flush()
    repository = AgendaRepository(session)
    assert await repository.busy_periods(workshop.mechanic_id, at(9), at(12)) == []
    [crossing] = await repository.busy_periods(workshop.other_mechanic_id, at(10), at(12))
    assert (crossing.start, crossing.end) == (at(9, 30), at(10, 30))  # whole, not clipped


async def test_busy_periods_keeps_the_instants_across_the_clock_change(session, workshop) -> None:
    start, end = datetime(2027, 3, 28, 1, 30, tzinfo=MADRID), datetime(2027, 3, 28, 3, 30, tzinfo=MADRID)
    session.add(block(workshop.mechanic_id, start, end))
    await session.flush()
    [period] = await AgendaRepository(session).busy_periods(workshop.mechanic_id, datetime(2027, 3, 28), datetime(2027, 3, 29))
    assert (period.start.astimezone(UTC), period.end.astimezone(UTC)) == (start.astimezone(UTC), end.astimezone(UTC))
    assert period.end.astimezone(UTC) - period.start.astimezone(UTC) == timedelta(hours=1)


@pytest.mark.parametrize("end", [at(10), at(9)])
async def test_busy_periods_rejects_an_empty_or_inverted_interval_without_querying(end) -> None:
    with pytest.raises(InvalidIntervalError):
        await AgendaRepository(None).busy_periods(1, at(10), end)  # type: ignore[arg-type]


async def test_busy_periods_of_an_unknown_mechanic_is_empty(session) -> None:
    assert await AgendaRepository(session).busy_periods(999_999, at(9), at(14)) == []


# --- upcoming_for_customer ----------------------------------------------------


async def test_upcoming_returns_only_future_confirmed_appointments(session, workshop) -> None:
    later, starting_now = workshop.appointment(at(16), at(17)), workshop.appointment(at(12), at(13))
    session.add_all(
        [
            later,
            starting_now,
            workshop.appointment(at(9), at(10)),  # past
            workshop.appointment(at(17), at(18), status="cancelled"),
            workshop.appointment(at(18), at(19), customer_id=workshop.other_customer_id),
        ]
    )
    await session.flush()
    upcoming = await AppointmentRepository(session).upcoming_for_customer(workshop.customer_id, at(12))
    assert [(a.appointment_id, a.start, a.end, a.service_name) for a in upcoming] == [(starting_now.id, at(12), at(13), "Frenos"), (later.id, at(16), at(17), "Frenos")]


async def test_upcoming_accepts_workshop_time_without_zone(session, workshop) -> None:
    session.add(workshop.appointment(at(12), at(13)))
    await session.flush()
    repository = AppointmentRepository(session)
    assert len(await repository.upcoming_for_customer(workshop.customer_id, datetime(2026, 12, 3, 12, 0))) == 1
    assert await repository.upcoming_for_customer(workshop.customer_id, datetime(2026, 12, 3, 12, 1)) == []


async def test_upcoming_of_an_unknown_customer_is_empty(session) -> None:
    assert await AppointmentRepository(session).upcoming_for_customer(999_999, at(9)) == []
