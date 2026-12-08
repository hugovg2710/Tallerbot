"""Free slots of a mechanic: pure functions, without database, clock or infrastructure.

Every instant is zone-aware. Comparisons and sums are done in UTC, because two
datetimes of the same zone are compared and added by wall-clock time, which is
wrong on the two nights a year the clocks change.
"""

from collections.abc import Collection, Sequence
from datetime import UTC, date, datetime, time, timedelta
from itertools import pairwise
from typing import Self
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, model_validator

from tallerbot.domain.models import BusyPeriod, TimeSlot

# Half-open interval [start, end) between two zone-aware instants.
Interval = tuple[datetime, datetime]

QUARTER_HOUR = timedelta(minutes=15)
MAX_WINDOW_DAYS = 120


def _on_quarter_hour(value: time) -> bool:
    return value.minute % 15 == 0 and value.second == 0 and value.microsecond == 0


class WorkingWindow(BaseModel):
    """A weekly working stretch in wall-clock time (0 = Monday), as stored in the database.

    It opens and closes on a quarter hour, so every start offered (opening plus a
    whole number of steps of 15 minutes or a multiple) falls on :00, :15, :30 or :45.
    """

    model_config = ConfigDict(frozen=True)

    weekday: int = Field(ge=0, le=6)
    start: time
    end: time

    @model_validator(mode="after")
    def _valid_stretch(self) -> Self:
        if self.start.tzinfo is not None or self.end.tzinfo is not None:
            raise ValueError("el horario es hora local del taller y no lleva zona horaria")
        if self.start >= self.end:
            raise ValueError("la apertura debe ser anterior al cierre")
        if not (_on_quarter_hour(self.start) and _on_quarter_hour(self.end)):
            raise ValueError("la apertura y el cierre deben caer en un cuarto de hora, sin segundos")
        return self


def _is_aware(value: datetime) -> bool:
    return value.tzinfo is not None and value.utcoffset() is not None


def _to_utc(intervals: Sequence[Interval]) -> list[Interval]:
    """Check that every interval is aware and not empty, and convert it to UTC."""
    converted = []
    for start, end in intervals:
        if not (_is_aware(start) and _is_aware(end)):
            raise ValueError("los intervalos deben llevar zona horaria")
        start_utc, end_utc = start.astimezone(UTC), end.astimezone(UTC)
        if start_utc >= end_utc:
            raise ValueError("el fin de un intervalo debe ser posterior a su inicio")
        converted.append((start_utc, end_utc))
    return converted


def subtract(free: Sequence[Interval], busy: Sequence[Interval]) -> list[Interval]:
    """Parts of ``free`` that share no instant with ``busy``, sorted and in UTC.

    Both lists may come unsorted and ``busy`` may overlap itself or fall outside
    ``free``. The inputs are not modified. Raises ``ValueError`` if an interval has
    no time zone or does not end after it starts, or if two free intervals overlap.
    """
    free_utc = sorted(_to_utc(free))
    busy_utc = sorted(_to_utc(busy))
    for (_, previous_end), (next_start, _) in pairwise(free_utc):
        if next_start < previous_end:
            raise ValueError("los intervalos libres no pueden pisarse")

    result: list[Interval] = []
    for start, end in free_utc:
        cursor = start  # everything before the cursor is already decided
        for busy_start, busy_end in busy_utc:
            if busy_start >= end:
                break  # sorted: the rest start even later
            if busy_end <= cursor:
                continue
            if busy_start > cursor:
                result.append((cursor, busy_start))
            cursor = max(cursor, busy_end)  # never goes back, even with overlapping busy periods
        if cursor < end:
            result.append((cursor, end))
    return result


def _validate(*, day_from: date, day_to: date, working_hours: Sequence[WorkingWindow], duration: timedelta, not_before: datetime, step: timedelta) -> None:
    if duration <= timedelta(0):
        raise ValueError("la duración del servicio debe ser positiva")
    if step <= timedelta(0) or step % QUARTER_HOUR:
        raise ValueError("el paso debe ser un múltiplo positivo de 15 minutos")
    if day_from > day_to:
        raise ValueError("el primer día de la ventana no puede ser posterior al último")
    if (day_to - day_from).days + 1 > MAX_WINDOW_DAYS:
        raise ValueError(f"la ventana no puede tener más de {MAX_WINDOW_DAYS} días")
    if not _is_aware(not_before):
        raise ValueError("la hora mínima debe llevar zona horaria")
    for weekday in range(7):
        windows = sorted((window for window in working_hours if window.weekday == weekday), key=lambda window: window.start)
        for previous, following in pairwise(windows):
            if following.start < previous.end:
                raise ValueError("dos franjas del mismo día no pueden pisarse")


def free_slots(
    *,
    day_from: date,
    day_to: date,
    working_hours: Sequence[WorkingWindow],
    closed_days: Collection[date],
    busy: Sequence[BusyPeriod],
    duration: timedelta,
    not_before: datetime,
    tz: ZoneInfo,
    step: timedelta = QUARTER_HOUR,
) -> list[TimeSlot]:
    """Slots of ``duration`` free between ``day_from`` and ``day_to`` (both included).

    Each slot starts at the opening of its working window plus a whole number of
    ``step``, not before ``not_before``, fits whole inside the window and shares no
    instant with ``busy``. They come sorted, without repeats and in zone ``tz``.
    The working hours are wall-clock time of ``tz`` on each day: an opening that
    does not exist or repeats on a clock change takes the first reading.

    Raises ``ValueError`` on invalid input, before computing anything.
    """
    _validate(day_from=day_from, day_to=day_to, working_hours=working_hours, duration=duration, not_before=not_before, step=step)
    busy_intervals = [(period.start, period.end) for period in busy]
    earliest = not_before.astimezone(UTC)

    slots: set[TimeSlot] = set()
    for offset in range((day_to - day_from).days + 1):
        day = day_from + timedelta(days=offset)
        if day in closed_days:
            continue
        for window in working_hours:
            if window.weekday != day.weekday():
                continue
            # combine with the zone: ZoneInfo decides that day's offset from UTC.
            opening = datetime.combine(day, window.start, tzinfo=tz).astimezone(UTC)
            closing = datetime.combine(day, window.end, tzinfo=tz).astimezone(UTC)
            for free_start, free_end in subtract([(opening, closing)], busy_intervals):
                # First start opening + k·step that is not before the free part or not_before.
                lower_bound = max(free_start, earliest)
                steps = -((opening - lower_bound) // step)  # ceiling of (lower_bound - opening) / step
                candidate = opening + max(steps, 0) * step
                while candidate + duration <= free_end:
                    slots.add(TimeSlot(start=candidate.astimezone(tz), duration=duration))
                    candidate += step
    return sorted(slots, key=lambda slot: slot.start.astimezone(UTC))
