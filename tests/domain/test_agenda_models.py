from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from pydantic import ValidationError

from tallerbot.domain import BusyKind, BusyPeriod, UpcomingAppointment

MADRID = ZoneInfo("Europe/Madrid")
TEN = datetime(2026, 12, 3, 10, 0, tzinfo=MADRID)
ELEVEN = datetime(2026, 12, 3, 11, 0, tzinfo=MADRID)


def busy(**changes) -> BusyPeriod:
    return BusyPeriod(**{"kind": "appointment", "start": TEN, "end": ELEVEN} | changes)


def upcoming(**changes) -> UpcomingAppointment:
    return UpcomingAppointment(**{"appointment_id": 7, "start": TEN, "end": ELEVEN, "service_name": "Frenos"} | changes)


def test_valid_busy_period_keeps_its_values() -> None:
    period = busy()
    assert (period.kind, period.start, period.end) == (BusyKind.APPOINTMENT, TEN, ELEVEN)


def test_unknown_kind_is_rejected() -> None:
    with pytest.raises(ValidationError):
        busy(kind="vacation")


@pytest.mark.parametrize("field", ["start", "end"])
def test_busy_period_without_timezone_is_rejected(field) -> None:
    with pytest.raises(ValidationError):
        busy(**{field: datetime(2026, 12, 3, 10, 30)})


def test_valid_upcoming_appointment_keeps_its_values() -> None:
    appointment = upcoming()
    assert (appointment.appointment_id, appointment.start, appointment.end, appointment.service_name) == (7, TEN, ELEVEN, "Frenos")


def test_empty_service_name_is_rejected() -> None:
    with pytest.raises(ValidationError):
        upcoming(service_name="")


@pytest.mark.parametrize("build", [busy, upcoming])
@pytest.mark.parametrize("end", [TEN, datetime(2026, 12, 3, 9, 0, tzinfo=MADRID)])
def test_end_not_after_start_is_rejected(build, end) -> None:
    with pytest.raises(ValidationError):
        build(end=end)


def test_end_is_compared_as_an_instant_not_as_wall_clock() -> None:
    # 2027-10-31: 02:00-03:00 happens twice. 02:15 the second time is 45 real minutes after 02:30 the first time.
    period = busy(start=datetime(2027, 10, 31, 2, 30, tzinfo=MADRID), end=datetime(2027, 10, 31, 2, 15, fold=1, tzinfo=MADRID))
    assert period.end.fold == 1


def test_busy_period_cannot_be_modified() -> None:
    period = busy()
    with pytest.raises(ValidationError):
        period.start = ELEVEN  # type: ignore[misc]
    assert period.start == TEN


def test_upcoming_appointment_cannot_be_modified() -> None:
    appointment = upcoming()
    with pytest.raises(ValidationError):
        appointment.service_name = "Otro"  # type: ignore[misc]
    assert appointment.service_name == "Frenos"
