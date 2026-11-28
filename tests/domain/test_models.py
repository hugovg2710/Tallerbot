from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from tallerbot.domain.models import TimeSlot

MADRID = UTC


def slot(start_hour: int, end_hour: int) -> TimeSlot:
    day = datetime(2026, 11, 30, tzinfo=MADRID)
    return TimeSlot(start=day.replace(hour=start_hour), end=day.replace(hour=end_hour))


def test_valid_slot_and_duration() -> None:
    assert slot(10, 11).duration == timedelta(hours=1)


@pytest.mark.parametrize(("start", "end"), [(11, 10), (10, 10)])
def test_end_must_be_after_start(start: int, end: int) -> None:
    with pytest.raises(ValidationError, match="posterior a Start"):
        slot(start, end)


def test_slot_is_immutable() -> None:
    mine = slot(10, 11)
    with pytest.raises(ValidationError):
        mine.end = mine.end.replace(hour=12)  # type: ignore[misc]
    assert mine.end == slot(10, 11).end


def test_naive_datetimes_are_rejected() -> None:
    with pytest.raises(ValidationError):
        TimeSlot(start=datetime(2026, 11, 30, 10), end=datetime(2026, 11, 30, 11))


@pytest.mark.parametrize(
    ("other", "expected"),
    [
        ((8, 9), False),  # entirely before
        ((8, 10), False),  # ends exactly when self starts
        ((9, 11), True),  # overlaps the start
        ((10, 12), True),  # identical
        ((10, 11), True),  # inside self
        ((11, 13), True),  # overlaps the end
        ((9, 13), True),  # contains self
        ((12, 14), False),  # starts exactly when self ends
        ((13, 14), False),  # entirely after
    ],
)
def test_overlaps_half_open_interval(other: tuple[int, int], expected: bool) -> None:
    mine = slot(10, 12)
    assert mine.overlaps(slot(*other)) is expected
    assert slot(*other).overlaps(mine) is expected  # symmetric
