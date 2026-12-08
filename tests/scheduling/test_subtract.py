"""Interval subtraction (scenarios of «Resta de intervalos» in the availability spec)."""

import copy
from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

import pytest

from tallerbot.scheduling.availability import Interval, subtract

MADRID = ZoneInfo("Europe/Madrid")
MONDAY = date(2027, 1, 11)


def span(start: str, end: str) -> Interval:
    """Madrid interval on Monday 11 January 2027, from "H:MM" strings."""
    return (_at(start), _at(end))


def _at(clock: str) -> datetime:
    hour, minute = (int(part) for part in clock.split(":"))
    return datetime.combine(MONDAY, time(hour, minute), tzinfo=MADRID)


def test_nothing_busy() -> None:
    assert subtract([span("9:00", "14:00")], []) == [span("9:00", "14:00")]


def test_busy_covering_everything() -> None:
    assert subtract([span("9:00", "14:00")], [span("8:00", "15:00")]) == []


def test_busy_outside() -> None:
    assert subtract([span("9:00", "14:00")], [span("15:00", "16:00")]) == [span("9:00", "14:00")]


def test_busy_touching_an_end() -> None:
    assert subtract([span("9:00", "14:00")], [span("14:00", "15:00")]) == [span("9:00", "14:00")]


def test_several_unsorted_busy() -> None:
    result = subtract([span("9:00", "14:00")], [span("12:30", "13:00"), span("10:00", "11:00")])
    assert result == [span("9:00", "10:00"), span("11:00", "12:30"), span("13:00", "14:00")]


def test_busy_overlapping_each_other() -> None:
    result = subtract([span("9:00", "14:00")], [span("10:00", "12:00"), span("11:00", "11:30")])
    assert result == [span("9:00", "10:00"), span("12:00", "14:00")]


def test_back_to_back_busy() -> None:
    result = subtract([span("9:00", "14:00")], [span("10:00", "11:00"), span("11:00", "12:00")])
    assert result == [span("9:00", "10:00"), span("12:00", "14:00")]


def test_unsorted_free() -> None:
    result = subtract([span("16:00", "19:00"), span("9:00", "14:00")], [span("10:00", "11:00")])
    assert result == [span("9:00", "10:00"), span("11:00", "14:00"), span("16:00", "19:00")]


def test_overlapping_free_is_rejected() -> None:
    with pytest.raises(ValueError):
        subtract([span("9:00", "12:00"), span("11:00", "14:00")], [])


@pytest.mark.parametrize(
    ("free", "busy"),
    [
        ([(datetime(2027, 1, 11, 9), _at("14:00"))], []),
        ([span("9:00", "14:00")], [(_at("10:00"), datetime(2027, 1, 11, 11))]),
    ],
    ids=["free", "busy"],
)
def test_interval_without_time_zone_is_rejected(free: list[Interval], busy: list[Interval]) -> None:
    with pytest.raises(ValueError):
        subtract(free, busy)


def test_interval_ending_before_it_starts_is_rejected() -> None:
    with pytest.raises(ValueError):
        subtract([span("9:00", "14:00")], [span("11:00", "10:00")])


def test_result_is_the_same_instants_whatever_the_input_zone() -> None:
    # 9:00 to 10:00 UTC is 10:00 to 11:00 in Madrid in winter.
    busy_utc = (datetime(2027, 1, 11, 9, tzinfo=UTC), datetime(2027, 1, 11, 10, tzinfo=UTC))
    assert subtract([span("9:00", "14:00")], [busy_utc]) == [span("9:00", "10:00"), span("11:00", "14:00")]


def test_inputs_are_not_modified() -> None:
    free = [span("16:00", "19:00"), span("9:00", "14:00")]
    busy = [span("12:30", "13:00"), span("10:00", "11:00")]
    free_before, busy_before = copy.deepcopy(free), copy.deepcopy(busy)
    subtract(free, busy)
    assert free == free_before
    assert busy == busy_before
