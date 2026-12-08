"""What is offered for each urgency: scenarios of the availability spec.

Unless a test says otherwise (as in the spec): Europe/Madrid, Monday to Friday
9:00-14:00 and 16:00-19:00, no closed days, nothing busy, now is Monday
11 January 2027 at 8:00 and the service is brakes (90 minutes).
"""

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest

from tallerbot.domain.enums import BusyKind, ServiceType, Urgency
from tallerbot.domain.models import BusyPeriod, TimeSlot
from tallerbot.scheduling.availability import WorkingWindow
from tallerbot.scheduling.policy import POLICY, business_days_after, find_offer_slots

MADRID = ZoneInfo("Europe/Madrid")
MON, TUE, WED = date(2027, 1, 11), date(2027, 1, 12), date(2027, 1, 13)

WEEKDAYS = [WorkingWindow(weekday=weekday, start=time(start), end=time(end)) for weekday in range(5) for start, end in ((9, 14), (16, 19))]


def at(day: date, clock: str = "0:00") -> datetime:
    """Instant from a day and an "H:MM" wall-clock string in Madrid."""
    hour, minute = (int(part) for part in clock.split(":"))
    return datetime.combine(day, time(hour, minute), tzinfo=MADRID)


def busy(start: datetime, end: datetime) -> BusyPeriod:
    return BusyPeriod(start=start, end=end, kind=BusyKind.APPOINTMENT)


def offer(**changes) -> list[TimeSlot]:
    """find_offer_slots with the default arguments of the spec, changing only ``changes``."""
    arguments = {
        "urgency": Urgency.MEDIUM,
        "service": ServiceType.BRAKES,
        "now": at(MON, "8:00"),
        "working_hours": WEEKDAYS,
        "closed_days": set(),
        "busy": [],
        "tz": MADRID,
    }
    return find_offer_slots(**(arguments | changes))


def when(slots: list[TimeSlot]) -> list[tuple[date, str]]:
    return [(slot.start.date(), slot.start.strftime("%H:%M")) for slot in slots]


# --- Días laborables ---------------------------------------------------------


@pytest.mark.parametrize(
    ("start", "n", "closed_days", "expected"),
    [
        (date(2026, 12, 18), 2, set(), date(2026, 12, 22)),
        (date(2027, 1, 15), 1, {date(2027, 1, 18)}, date(2027, 1, 19)),
        (date(2027, 1, 16), 1, set(), date(2027, 1, 18)),
        (date(2027, 1, 16), 0, set(), date(2027, 1, 16)),
    ],
    ids=["skips-weekend", "skips-closed-day", "starts-on-saturday", "zero-days"],
)
def test_business_days_after(start: date, n: int, closed_days: set[date], expected: date) -> None:
    assert business_days_after(start, n, closed_days) == expected


def test_a_negative_number_of_business_days_is_rejected() -> None:
    with pytest.raises(ValueError):
        business_days_after(date(2027, 1, 11), -1, set())


# --- Política por urgencia ---------------------------------------------------


def test_policy_table() -> None:
    assert {urgency: policy.business_days for urgency, policy in POLICY.items()} == {
        Urgency.CRITICAL: 1,
        Urgency.HIGH: 2,
        Urgency.MEDIUM: 5,
        Urgency.LOW: 22,
    }
    assert all(policy.allow_pick_date and policy.max_offered == 4 for policy in POLICY.values())
    assert [urgency for urgency, policy in POLICY.items() if policy.warn_danger] == [Urgency.CRITICAL]


@pytest.mark.parametrize(
    ("urgency", "last_day"),
    [(Urgency.CRITICAL, TUE), (Urgency.HIGH, WED), (Urgency.MEDIUM, date(2027, 1, 18)), (Urgency.LOW, date(2027, 2, 10))],
)
def test_window_reaches_the_last_business_day_and_no_further(urgency: Urgency, last_day: date) -> None:
    slots = offer(urgency=urgency, busy=[busy(at(MON), at(last_day))])
    # With a longer window the afternoon and morning of the next day would come before 10:30.
    assert when(slots) == [(last_day, start) for start in ("09:00", "10:30", "12:00", "16:00")]


def test_a_weekend_today_does_not_count() -> None:
    slots = offer(urgency=Urgency.CRITICAL, now=at(date(2027, 1, 16), "9:00"))
    assert {slot.start.date() for slot in slots} == {date(2027, 1, 18)}


def test_closure_longer_than_the_search_gives_nothing_without_error() -> None:
    closed = {MON + timedelta(days=offset) for offset in range((date(2027, 6, 30) - MON).days + 1)}
    assert offer(urgency=Urgency.LOW, closed_days=closed) == []


def test_the_search_stops_exactly_at_day_120() -> None:
    day_120 = date(2027, 5, 10)
    closed = {MON + timedelta(days=offset) for offset in range((day_120 - MON).days)}
    slots = offer(urgency=Urgency.LOW, closed_days=closed)
    # With one more day, the 11th would come before the second slot of the 10th.
    assert when(slots) == [(day_120, start) for start in ("09:00", "10:30", "12:00", "16:00")]


def test_today_is_the_workshop_date_even_if_now_comes_in_utc() -> None:
    slots = offer(urgency=Urgency.CRITICAL, now=datetime(2027, 1, 11, 23, 30, tzinfo=UTC))
    assert when(slots) == [(TUE, "09:00"), (TUE, "16:00"), (WED, "09:00"), (WED, "16:00")]


def test_offer_after_the_march_clock_change() -> None:
    slots = offer(now=at(date(2027, 3, 26), "18:00"))
    assert when(slots)[0] == (date(2027, 3, 29), "09:00")
    assert slots[0].start.astimezone(UTC) == datetime(2027, 3, 29, 7, 0, tzinfo=UTC)


def test_a_naive_now_is_rejected() -> None:
    with pytest.raises(ValueError):
        offer(now=datetime(2027, 1, 11, 8, 0))


# --- Antelación mínima de una hora -------------------------------------------


@pytest.mark.parametrize(("now", "first"), [("8:55", "10:00"), ("8:00", "09:00")])
def test_first_slot_leaves_an_hour_of_notice(now: str, first: str) -> None:
    assert when(offer(now=at(MON, now)))[0] == (MON, first)


# --- Reparto de los huecos ofrecidos -----------------------------------------


def test_offers_are_spread_over_mornings_and_afternoons() -> None:
    assert when(offer()) == [(MON, "09:00"), (MON, "16:00"), (TUE, "09:00"), (TUE, "16:00")]


def test_offers_are_completed_with_slots_that_do_not_overlap() -> None:
    slots = offer(urgency=Urgency.CRITICAL, busy=[busy(at(MON), at(TUE))])
    assert when(slots) == [(TUE, "09:00"), (TUE, "10:30"), (TUE, "12:00"), (TUE, "16:00")]


def test_fewer_than_four_when_no_more_fit() -> None:
    periods = [busy(at(MON), at(TUE)), busy(at(TUE, "14:00"), at(WED))]
    assert when(offer(urgency=Urgency.CRITICAL, busy=periods)) == [(TUE, "09:00"), (TUE, "10:30"), (TUE, "12:00")]


# --- Una sola ampliación -----------------------------------------------------


def test_the_window_is_doubled_when_nothing_is_free() -> None:
    slots = offer(urgency=Urgency.CRITICAL, busy=[busy(at(MON), at(WED))])
    assert {slot.start.date() for slot in slots} == {WED}


def test_the_window_is_doubled_only_once() -> None:
    assert offer(urgency=Urgency.CRITICAL, busy=[busy(at(MON), at(date(2027, 1, 14)))]) == []


def test_a_single_slot_does_not_widen_the_window() -> None:
    periods = [busy(at(MON), at(TUE, "12:30")), busy(at(TUE, "14:00"), at(WED))]
    assert when(offer(urgency=Urgency.CRITICAL, busy=periods)) == [(TUE, "12:30")]


def test_the_widened_window_has_twice_the_business_days() -> None:
    # Medium: 5 business days, so the widened window ends on the 10th, Monday 25.
    last_day = date(2027, 1, 25)
    assert {slot.start.date() for slot in offer(busy=[busy(at(MON), at(last_day))])} == {last_day}
    assert offer(busy=[busy(at(MON), at(date(2027, 1, 26)))]) == []


# --- Servicios sin duración --------------------------------------------------


def test_a_service_without_duration_gets_no_slots() -> None:
    assert offer(urgency=Urgency.CRITICAL, service=ServiceType.OTHER) == []
