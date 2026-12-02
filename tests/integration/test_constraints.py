"""Overlap rules of the migrated database (scenarios of the ``database`` spec)."""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy.exc import IntegrityError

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
