"""Free-slot calculation: scenarios of the availability spec.

Unless a test says otherwise (as in the spec): Europe/Madrid, Monday to Friday
9:00-14:00 and 16:00-19:00, 90 minutes, step of 15, no closed days, nothing busy
and a minimum start before the whole window.
"""

import copy
from datetime import UTC, date, datetime, time, timedelta
from itertools import pairwise
from zoneinfo import ZoneInfo

import pytest

from tallerbot.domain.enums import BusyKind
from tallerbot.domain.models import BusyPeriod, TimeSlot
from tallerbot.scheduling.availability import WorkingWindow, free_slots

MADRID = ZoneInfo("Europe/Madrid")
MONDAY = date(2027, 1, 11)

WEEKDAYS = [WorkingWindow(weekday=weekday, start=time(start), end=time(end)) for weekday in range(5) for start, end in ((9, 14), (16, 19))]


def at(day: date, clock: str, tz: ZoneInfo = MADRID) -> datetime:
    """Instant from a day and an "H:MM" wall-clock string in ``tz``."""
    hour, minute = (int(part) for part in clock.split(":"))
    return datetime.combine(day, time(hour, minute), tzinfo=tz)


def busy(start: datetime, end: datetime, kind: BusyKind = BusyKind.APPOINTMENT) -> BusyPeriod:
    return BusyPeriod(start=start, end=end, kind=kind)


def compute(**changes) -> list[TimeSlot]:
    """free_slots with the default arguments of the spec, changing only ``changes``."""
    arguments = {
        "day_from": MONDAY,
        "day_to": MONDAY,
        "working_hours": WEEKDAYS,
        "closed_days": set(),
        "busy": [],
        "duration": timedelta(minutes=90),
        "not_before": at(date(2027, 1, 1), "0:00"),
        "tz": MADRID,
    }
    return free_slots(**(arguments | changes))


def starts(slots: list[TimeSlot], day: date = MONDAY) -> list[str]:
    """Local start times ("HH:MM") of the slots of ``day``."""
    return [slot.start.strftime("%H:%M") for slot in slots if slot.start.date() == day]


def morning(slots: list[TimeSlot], day: date = MONDAY) -> list[str]:
    return [start for start in starts(slots, day) if start < "14:00"]


def afternoon(slots: list[TimeSlot], day: date = MONDAY) -> list[str]:
    return [start for start in starts(slots, day) if start >= "14:00"]


def every(first: str, last: str, minutes: int = 15) -> list[str]:
    """Wall-clock times ("HH:MM") from ``first`` to ``last``, both included."""
    current, end = at(MONDAY, first), at(MONDAY, last)
    times = []
    while current <= end:
        times.append(current.strftime("%H:%M"))
        current += timedelta(minutes=minutes)
    return times


# --- Horario inválido rechazado: the working window itself -----------------


def test_window_the_wrong_way_round_is_rejected() -> None:
    with pytest.raises(ValueError):
        WorkingWindow(weekday=0, start=time(14), end=time(9))


def test_window_on_a_weekday_that_does_not_exist_is_rejected() -> None:
    with pytest.raises(ValueError):
        WorkingWindow(weekday=7, start=time(9), end=time(14))


@pytest.mark.parametrize(("start", "end"), [(time(9, 10), time(14)), (time(9), time(14, 0, 30))], ids=["minute", "seconds"])
def test_window_off_a_quarter_hour_is_rejected(start: time, end: time) -> None:
    with pytest.raises(ValueError):
        WorkingWindow(weekday=0, start=start, end=end)


def test_window_with_a_time_zone_is_rejected() -> None:
    with pytest.raises(ValueError):
        WorkingWindow(weekday=0, start=time(9, tzinfo=MADRID), end=time(14, tzinfo=MADRID))


def test_window_on_quarter_hours_is_accepted() -> None:
    window = WorkingWindow(weekday=0, start=time(9, 15), end=time(13, 45))
    assert (window.start, window.end) == (time(9, 15), time(13, 45))


# --- Parámetros inválidos rechazados ----------------------------------------


@pytest.mark.parametrize(
    "changes",
    [
        {"duration": timedelta(0)},
        {"step": timedelta(minutes=-15)},
        {"step": timedelta(minutes=20)},
        {"day_from": date(2027, 1, 15), "day_to": date(2027, 1, 11)},
        {"day_from": date(2027, 1, 11), "day_to": date(2027, 5, 11)},
        {"not_before": datetime(2027, 1, 11, 10)},
    ],
    ids=["zero-duration", "negative-step", "step-not-multiple-of-15", "window-reversed", "window-over-120-days", "naive-not-before"],
)
def test_invalid_parameters_are_rejected(changes: dict) -> None:
    with pytest.raises(ValueError):
        compute(**changes)


def test_window_of_120_days_is_accepted() -> None:
    slots = compute(day_from=date(2027, 1, 11), day_to=date(2027, 5, 10))
    assert starts(slots, date(2027, 5, 10))


# --- Horario inválido rechazado: the schedule as a whole --------------------


def test_overlapping_windows_on_the_same_day_are_rejected() -> None:
    hours = [WorkingWindow(weekday=0, start=time(9), end=time(14)), WorkingWindow(weekday=0, start=time(13, 15), end=time(15))]
    with pytest.raises(ValueError):
        compute(working_hours=hours)


def test_back_to_back_windows_are_accepted() -> None:
    hours = [WorkingWindow(weekday=0, start=time(9), end=time(14)), WorkingWindow(weekday=0, start=time(14), end=time(16))]
    assert compute(working_hours=hours)


# --- Huecos solo dentro del horario semanal ---------------------------------


def test_weekend() -> None:
    assert compute(day_from=date(2027, 1, 16), day_to=date(2027, 1, 17)) == []


def test_free_day() -> None:
    slots = compute()
    assert morning(slots) == every("9:00", "12:30")
    assert afternoon(slots) == every("16:00", "17:30")


def test_both_ends_of_the_window_are_included() -> None:
    slots = compute(day_from=date(2027, 1, 11), day_to=date(2027, 1, 12))
    assert {slot.start.date() for slot in slots} == {date(2027, 1, 11), date(2027, 1, 12)}


def test_no_working_hours() -> None:
    assert compute(day_to=date(2027, 1, 15), working_hours=[]) == []


# --- Días cerrados sin huecos -----------------------------------------------


def test_closed_weekday() -> None:
    slots = compute(day_to=date(2027, 1, 15), closed_days={date(2027, 1, 13)})
    assert {slot.start.date() for slot in slots} == {date(2027, 1, day) for day in (11, 12, 14, 15)}


# --- Huecos que no pisan nada ocupado ---------------------------------------


def test_appointment_mid_morning() -> None:
    slots = compute(busy=[busy(at(MONDAY, "10:00"), at(MONDAY, "11:00"))])
    assert morning(slots) == every("11:00", "12:30")


def test_slot_exactly_between_two_appointments() -> None:
    slots = compute(busy=[busy(at(MONDAY, "9:00"), at(MONDAY, "10:30")), busy(at(MONDAY, "12:00"), at(MONDAY, "14:00"))])
    assert morning(slots) == ["10:30"]


def test_back_to_back_busy_periods() -> None:
    slots = compute(busy=[busy(at(MONDAY, "10:00"), at(MONDAY, "11:00")), busy(at(MONDAY, "11:00"), at(MONDAY, "12:00"))])
    assert morning(slots) == every("12:00", "12:30")


def test_busy_period_in_utc() -> None:
    # 9:00 to 10:00 UTC is 10:00 to 11:00 in Madrid in winter.
    slots = compute(busy=[busy(at(MONDAY, "9:00", UTC), at(MONDAY, "10:00", UTC))])
    assert morning(slots) == every("11:00", "12:30")


def test_whole_day_block() -> None:
    slots = compute(busy=[busy(at(MONDAY, "0:00"), at(date(2027, 1, 12), "0:00"), BusyKind.BLOCK)])
    assert starts(slots) == []


def test_busy_since_the_day_before() -> None:
    slots = compute(busy=[busy(at(date(2027, 1, 10), "18:00"), at(MONDAY, "9:30"), BusyKind.BLOCK)])
    assert starts(slots)[0] == "09:30"


def test_busy_for_several_days() -> None:
    slots = compute(day_to=date(2027, 1, 14), busy=[busy(at(MONDAY, "9:00"), at(date(2027, 1, 13), "19:00"), BusyKind.BLOCK)])
    assert slots
    assert {slot.start.date() for slot in slots} == {date(2027, 1, 14)}


# --- El servicio cabe entero ------------------------------------------------


@pytest.mark.parametrize(
    ("minutes", "expected"),
    [
        (90, every("11:00", "12:30")),
        (60, ["09:00", *every("11:00", "13:00")]),
        (30, [*every("9:00", "9:30"), *every("11:00", "13:30")]),
        (15, [*every("9:00", "9:45"), *every("11:00", "13:45")]),
    ],
)
def test_durations_around_an_appointment(minutes: int, expected: list[str]) -> None:
    slots = compute(duration=timedelta(minutes=minutes), busy=[busy(at(MONDAY, "10:00"), at(MONDAY, "11:00"))])
    assert morning(slots) == expected
    assert all(slot.duration == timedelta(minutes=minutes) for slot in slots)


def test_service_longer_than_any_window() -> None:
    assert compute(day_to=date(2027, 1, 15), duration=timedelta(hours=6)) == []


def test_45_minute_service() -> None:
    slots = compute(duration=timedelta(minutes=45), busy=[busy(at(MONDAY, "9:00"), at(MONDAY, "10:15"))])
    assert starts(slots)[0] == "10:15"


# --- Inicios alineados al paso desde la apertura ----------------------------


def test_starts_on_quarter_hours() -> None:
    slots = compute(duration=timedelta(minutes=60), busy=[busy(at(MONDAY, "9:00"), at(MONDAY, "9:20")), busy(at(MONDAY, "16:00"), at(MONDAY, "16:50"))])
    assert {slot.start.minute for slot in slots} <= {0, 15, 30, 45}
    assert morning(slots)[0] == "09:30"
    assert afternoon(slots)[0] == "17:00"


def test_free_stretch_not_starting_on_a_step() -> None:
    slots = compute(duration=timedelta(minutes=60), busy=[busy(at(MONDAY, "9:00"), at(MONDAY, "10:20"))])
    assert starts(slots)[0] == "10:30"


def test_another_step() -> None:
    slots = compute(step=timedelta(minutes=30))
    assert morning(slots) == every("9:00", "12:30", minutes=30)


# --- Hora mínima de inicio --------------------------------------------------


@pytest.mark.parametrize(
    "not_before",
    [at(MONDAY, "10:17"), at(MONDAY, "10:30"), at(MONDAY, "9:17", UTC)],
    ids=["mid-morning", "on-a-possible-start", "in-utc"],
)
def test_minimum_start(not_before: datetime) -> None:
    assert starts(compute(not_before=not_before))[0] == "10:30"


def test_minimum_start_after_the_window() -> None:
    assert compute(day_to=date(2027, 1, 15), not_before=at(date(2027, 1, 18), "9:00")) == []


# --- Horario en hora local del taller ---------------------------------------


@pytest.mark.parametrize(
    ("day", "utc_hour"),
    [(date(2027, 3, 26), 8), (date(2027, 3, 29), 7), (date(2027, 11, 1), 8)],
    ids=["before-march-change", "after-march-change", "after-october-change"],
)
def test_opening_is_local_time_of_each_day(day: date, utc_hour: int) -> None:
    first = compute(day_from=day, day_to=day)[0]
    assert first.start.strftime("%H:%M") == "09:00"
    assert first.start.astimezone(UTC) == datetime(day.year, day.month, day.day, utc_hour, tzinfo=UTC)


# --- Huecos en la zona del taller -------------------------------------------


def test_slots_in_the_workshop_zone_with_inputs_in_utc() -> None:
    slots = compute(not_before=at(MONDAY, "0:00", UTC), busy=[busy(at(MONDAY, "9:00", UTC), at(MONDAY, "10:00", UTC))])
    assert slots
    assert all(slot.start.utcoffset() == timedelta(hours=1) for slot in slots)


# --- Huecos ordenados y sin repetidos ---------------------------------------


def test_several_weeks_sorted_without_repeats() -> None:
    slots = compute(day_to=date(2027, 1, 31))
    instants = [slot.start.astimezone(UTC) for slot in slots]
    assert instants
    assert all(earlier < later for earlier, later in pairwise(instants))


# --- Entradas sin modificar -------------------------------------------------


def test_inputs_are_not_modified() -> None:
    working_hours = list(reversed(WEEKDAYS))
    closed_days = {date(2027, 1, 13)}
    busy_periods = [busy(at(MONDAY, "12:00"), at(MONDAY, "13:00")), busy(at(MONDAY, "9:30"), at(MONDAY, "10:00"))]
    before = copy.deepcopy((working_hours, closed_days, busy_periods))
    compute(day_to=date(2027, 1, 15), working_hours=working_hours, closed_days=closed_days, busy=busy_periods)
    assert (working_hours, closed_days, busy_periods) == before
