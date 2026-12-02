"""Closed lists of values of the booking domain."""

from collections.abc import Mapping
from enum import StrEnum
from types import MappingProxyType
from typing import Self


class _TolerantStrEnum(StrEnum):
    """StrEnum that ignores case and surrounding whitespace when built from text.

    The LLM may answer "HIGH" or " high "; both mean ``high``. Anything that is
    not in the list is still rejected.
    """

    @classmethod
    def _missing_(cls, value: object) -> Self | None:
        if isinstance(value, str):
            normalized = value.strip().lower()
            for member in cls:
                if member.value == normalized:
                    return member
        return None


class Channel(_TolerantStrEnum):
    """Messaging channel a message came from."""

    TELEGRAM = "telegram"


class Intent(_TolerantStrEnum):
    """What the customer wants."""

    BOOK_APPOINTMENT = "book_appointment"
    CHECK_APPOINTMENT = "check_appointment"
    RESCHEDULE_APPOINTMENT = "reschedule_appointment"
    CANCEL_APPOINTMENT = "cancel_appointment"
    TECHNICAL_QUESTION = "technical_question"
    QUOTE_REQUEST = "quote_request"
    VEHICLE_STATUS = "vehicle_status"
    WORKSHOP_INFO = "workshop_info"
    COMPLAINT = "complaint"
    GREETING = "greeting"
    OTHER = "other"


class Urgency(_TolerantStrEnum):
    """How urgent the customer's problem is.

    Do not compare members with ``<`` or ``max()``: a StrEnum compares text
    alphabetically ("high" < "low"). Use ``URGENCY_RANK`` or ``max_urgency``.
    """

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ServiceType(_TolerantStrEnum):
    """Kind of work the workshop does. Durations live in the catalog."""

    OIL_CHANGE = "oil_change"
    MAINTENANCE = "maintenance"
    BRAKES = "brakes"
    TYRES = "tyres"
    DIAGNOSIS = "diagnosis"
    ELECTRICAL = "electrical"
    AIR_CONDITIONING = "air_conditioning"
    SPARK_PLUGS = "spark_plugs"
    SUSPENSION = "suspension"
    WHEEL_ALIGNMENT = "wheel_alignment"
    PRE_ITV = "pre_itv"
    OTHER = "other"


class AppointmentStatus(_TolerantStrEnum):
    """State of an appointment (phase 2 adds completed and no_show)."""

    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"


class BusyKind(_TolerantStrEnum):
    """Why a mechanic is busy: a confirmed appointment or an agenda block."""

    APPOINTMENT = "appointment"
    BLOCK = "block"


URGENCY_RANK: Mapping[Urgency, int] = MappingProxyType(
    {
        Urgency.LOW: 0,
        Urgency.MEDIUM: 1,
        Urgency.HIGH: 2,
        Urgency.CRITICAL: 3,
    }
)


def max_urgency(a: Urgency, b: Urgency) -> Urgency:
    """Return the more urgent of two urgencies, using URGENCY_RANK."""
    return max(a, b, key=URGENCY_RANK.__getitem__)
