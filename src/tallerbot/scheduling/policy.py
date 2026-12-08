"""What is offered to a customer: which days are searched and which free slots are shown.

``availability`` answers what is free; this module decides what to offer. Like the
rest of ``scheduling``, it is pure: the current time and the agenda come as arguments.
"""

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from types import MappingProxyType
from zoneinfo import ZoneInfo

from tallerbot.domain.catalog import SERVICE_CATALOG
from tallerbot.domain.enums import ServiceType, Urgency
from tallerbot.domain.models import BusyPeriod, TimeSlot
from tallerbot.scheduling.availability import MAX_WINDOW_DAYS, WorkingWindow, free_slots

MIN_NOTICE = timedelta(hours=1)  # no slot offered starts sooner than this
_SATURDAY = 5  # date.weekday(): Monday is 0


@dataclass(frozen=True)
class UrgencyPolicy:
    """What an urgency gets. The bot will use ``warn_danger`` and ``allow_pick_date``."""

    business_days: int  # how far ahead to search, today being day 0
    warn_danger: bool = False  # tell the customer that driving like this can be dangerous
    allow_pick_date: bool = True
    max_offered: int = 4


POLICY: Mapping[Urgency, UrgencyPolicy] = MappingProxyType(
    {
        Urgency.CRITICAL: UrgencyPolicy(business_days=1, warn_danger=True),
        Urgency.HIGH: UrgencyPolicy(business_days=2),
        Urgency.MEDIUM: UrgencyPolicy(business_days=5),
        Urgency.LOW: UrgencyPolicy(business_days=22),
    }
)


def business_days_after(start: date, n: int, closed_days: Collection[date]) -> date:
    """The ``n``-th business day after ``start``, which is day 0.

    Saturdays, Sundays and ``closed_days`` do not count. Raises ``ValueError`` if
    ``n`` is negative.
    """
    if n < 0:
        raise ValueError("el número de días laborables no puede ser negativo")
    day = start
    remaining = n
    while remaining:
        day += timedelta(days=1)
        if day.weekday() < _SATURDAY and day not in closed_days:
            remaining -= 1
    return day


def _spread(slots: Sequence[TimeSlot], working_hours: Sequence[WorkingWindow], limit: int) -> list[TimeSlot]:
    """At most ``limit`` of the sorted ``slots``, spread over mornings and afternoons.

    First the earliest slot of each working window of each day; if that is not
    enough, the earliest ones that do not overlap any slot already chosen.
    """
    first_of_window: dict[tuple[date, time], TimeSlot] = {}
    for slot in slots:
        day = slot.start.date()
        # The window of a slot is the last one of its weekday that opened before it.
        opening = max(window.start for window in working_hours if window.weekday == day.weekday() and window.start <= slot.start.time())
        first_of_window.setdefault((day, opening), slot)

    chosen = list(first_of_window.values())[:limit]
    for slot in slots:
        if len(chosen) == limit:
            break
        if not any(slot.overlaps(other) for other in chosen):
            chosen.append(slot)
    return sorted(chosen, key=lambda slot: slot.start.astimezone(UTC))


def find_offer_slots(
    *,
    urgency: Urgency,
    service: ServiceType,
    now: datetime,
    working_hours: Sequence[WorkingWindow],
    closed_days: Collection[date],
    busy: Sequence[BusyPeriod],
    tz: ZoneInfo,
) -> list[TimeSlot]:
    """Slots to offer for ``service`` with ``urgency``, sorted and in zone ``tz``.

    It searches from today up to the business days of the urgency and, only if that
    gives nothing, once more up to twice as many. An empty list means the mechanic
    has to handle the request: nothing is free, or the service has no duration.

    Raises ``ValueError`` if ``now`` has no time zone or the schedule is invalid.
    """
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("la hora actual debe llevar zona horaria")
    duration = SERVICE_CATALOG[service].duration
    if duration is None:
        return []

    policy = POLICY[urgency]
    today = now.astimezone(tz).date()
    not_before = now.astimezone(UTC) + MIN_NOTICE
    last_searchable = today + timedelta(days=MAX_WINDOW_DAYS - 1)
    for business_days in (policy.business_days, 2 * policy.business_days):
        slots = free_slots(
            day_from=today,
            day_to=min(business_days_after(today, business_days, closed_days), last_searchable),
            working_hours=working_hours,
            closed_days=closed_days,
            busy=busy,
            duration=duration,
            not_before=not_before,
            tz=tz,
        )
        if slots:
            return _spread(slots, working_hours, policy.max_offered)
    return []
