"""Overlap rules of the migrated database (scenarios of the ``database`` spec)."""

from datetime import datetime, time
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy.exc import IntegrityError

from tallerbot.db.models import WorkingHours

MADRID = ZoneInfo("Europe/Madrid")


def at(hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, 3, hour, minute, tzinfo=MADRID)


async def test_overlapping_appointment_is_rejected(session, workshop) -> None:
    session.add(workshop.appointment(at(10), at(11)))
    await session.flush()
    session.add(workshop.appointment(at(10, 30), at(11, 30)))
    with pytest.raises(IntegrityError) as error:
        await session.flush()
    assert error.value.orig.sqlstate == "23P01"


async def test_back_to_back_appointments_are_accepted(session, workshop) -> None:
    session.add_all([workshop.appointment(at(10), at(11)), workshop.appointment(at(11), at(12))])
    await session.flush()


async def test_cancelled_appointment_frees_the_slot(session, workshop) -> None:
    cancelled = workshop.appointment(at(10), at(11))
    session.add(cancelled)
    await session.flush()
    cancelled.status = "cancelled"
    await session.flush()
    session.add(workshop.appointment(at(10), at(11)))
    await session.flush()


def window(mechanic_id: int, start: time, end: time, weekday: int = 0) -> WorkingHours:
    return WorkingHours(mechanic_id=mechanic_id, weekday=weekday, start_time=start, end_time=end)


async def test_window_on_quarter_hours_is_accepted(session, workshop) -> None:
    session.add(window(workshop.mechanic_id, time(9, 15), time(13, 45)))
    await session.flush()


@pytest.mark.parametrize(("start", "end"), [(time(9, 10), time(14)), (time(9), time(14, 0, 30))], ids=["start-off-quarter", "end-with-seconds"])
async def test_window_off_a_quarter_hour_is_rejected(session, workshop, start: time, end: time) -> None:
    session.add(window(workshop.mechanic_id, start, end))
    with pytest.raises(IntegrityError) as error:
        await session.flush()
    assert error.value.orig.sqlstate == "23514"
    assert error.value.orig.diag.constraint_name == "working_hours_quarter_hour"


async def test_overlapping_windows_are_rejected(session, workshop) -> None:
    session.add(window(workshop.mechanic_id, time(9), time(14)))
    await session.flush()
    session.add(window(workshop.mechanic_id, time(13, 15), time(15)))
    with pytest.raises(IntegrityError) as error:
        await session.flush()
    assert error.value.orig.sqlstate == "23P01"


async def test_back_to_back_windows_are_accepted(session, workshop) -> None:
    session.add_all([window(workshop.mechanic_id, time(9), time(14)), window(workshop.mechanic_id, time(14), time(16))])
    await session.flush()


async def test_windows_of_another_day_or_mechanic_are_accepted(session, workshop) -> None:
    session.add(window(workshop.mechanic_id, time(9), time(14)))
    await session.flush()
    session.add_all([window(workshop.mechanic_id, time(9), time(14), weekday=1), window(workshop.other_mechanic_id, time(9), time(14))])
    await session.flush()
