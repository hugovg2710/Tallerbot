from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from pydantic import ValidationError

from tallerbot.domain.models import TimeSlot

MADRID = ZoneInfo("Europe/Madrid")


def slot(hour: int, minute: int, minutes: int, *, tz=MADRID, day=(2026, 12, 1)) -> TimeSlot:
    return TimeSlot(start=datetime(*day, hour, minute, tzinfo=tz), duration=timedelta(minutes=minutes))


# --- creation ---------------------------------------------------------------


def test_valid_slot_is_created() -> None:
    assert slot(9, 0, 90).duration == timedelta(minutes=90)


def test_start_without_timezone_is_rejected() -> None:
    with pytest.raises(ValidationError):
        TimeSlot(start=datetime(2026, 12, 1, 9, 0), duration=timedelta(minutes=60))


@pytest.mark.parametrize("minutes", [0, -30])
def test_zero_or_negative_duration_is_rejected(minutes) -> None:
    with pytest.raises(ValidationError):
        slot(9, 0, minutes)


# --- end --------------------------------------------------------------------


def test_end_on_a_normal_day() -> None:
    assert slot(9, 0, 90).end == datetime(2026, 12, 1, 10, 30, tzinfo=MADRID)


def test_end_keeps_the_zone_of_the_start() -> None:
    assert slot(9, 0, 90).end.tzinfo == MADRID


def test_end_across_the_october_clock_change() -> None:
    # 2026-10-25: 02:00-03:00 happens twice. 01:30 CEST + 3 h real = 03:30 CET.
    s = slot(1, 30, 180, day=(2026, 10, 25))
    assert (s.end.hour, s.end.minute) == (3, 30)
    assert s.end.astimezone(UTC) - s.start.astimezone(UTC) == timedelta(hours=3)


def test_end_across_the_march_clock_change() -> None:
    # 2027-03-28: 02:00-03:00 does not exist. 01:30 CET + 1 h real = 03:30 CEST.
    s = slot(1, 30, 60, day=(2027, 3, 28))
    assert (s.end.hour, s.end.minute) == (3, 30)
    assert s.end.astimezone(UTC) - s.start.astimezone(UTC) == timedelta(hours=1)


# --- immutability and equality ----------------------------------------------


def test_slot_cannot_be_modified() -> None:
    s = slot(9, 0, 60)
    with pytest.raises(ValidationError):
        s.duration = timedelta(minutes=90)  # type: ignore[misc]
    assert s.duration == timedelta(minutes=60)


def test_same_instant_in_different_zones_is_equal() -> None:
    assert slot(9, 0, 60) == slot(8, 0, 60, tz=UTC)  # winter: Madrid is UTC+1


def test_equal_slots_in_different_zones_are_one_set_element() -> None:
    assert len({slot(9, 0, 60), slot(8, 0, 60, tz=UTC)}) == 1


def test_same_start_different_duration_is_not_equal() -> None:
    assert slot(9, 0, 60) != slot(9, 0, 90)


# --- overlaps ---------------------------------------------------------------


def test_back_to_back_slots_do_not_overlap() -> None:
    a, b = slot(9, 0, 60), slot(10, 0, 60)
    assert not a.overlaps(b)
    assert not b.overlaps(a)


def test_partial_overlap_in_both_orders() -> None:
    a, b = slot(9, 0, 60), slot(9, 30, 60)
    assert a.overlaps(b)
    assert b.overlaps(a)


def test_one_slot_inside_another_in_both_orders() -> None:
    a, b = slot(9, 0, 180), slot(10, 0, 60)
    assert a.overlaps(b)
    assert b.overlaps(a)


def test_separated_slots_do_not_overlap() -> None:
    a, b = slot(9, 0, 60), slot(11, 0, 60)
    assert not a.overlaps(b)
    assert not b.overlaps(a)


def test_overlap_across_different_zones_in_winter() -> None:
    a = slot(9, 0, 60)  # 09:00-10:00 Madrid
    b = slot(7, 30, 60, tz=UTC)  # 07:30 UTC = 08:30 Madrid -> 08:30-09:30
    assert a.overlaps(b)
    assert b.overlaps(a)


def test_back_to_back_across_different_zones_do_not_overlap() -> None:
    a = slot(9, 0, 60)  # ends 10:00 Madrid = 09:00 UTC
    b = slot(9, 0, 60, tz=UTC)  # starts 09:00 UTC
    assert not a.overlaps(b)


def test_no_overlap_across_the_october_clock_change() -> None:
    # A really ends at 03:30 (not 04:30 as the wall clock suggests); B starts at 04:00.
    a = slot(1, 30, 180, day=(2026, 10, 25))
    b = slot(4, 0, 60, day=(2026, 10, 25))
    assert not a.overlaps(b)
    assert not b.overlaps(a)


def test_overlap_across_the_march_clock_change() -> None:
    # 2027-03-28: 01:30 CET + 2 h real ends at 04:30 CEST (the wall clock would say 03:30).
    a = slot(1, 30, 120, day=(2027, 3, 28))
    b = slot(4, 0, 60, day=(2027, 3, 28))
    assert a.overlaps(b)
    assert b.overlaps(a)
