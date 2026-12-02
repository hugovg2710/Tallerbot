"""Booking domain: closed value lists, catalog and data models (no infrastructure)."""

from tallerbot.domain.catalog import SERVICE_CATALOG, ServiceInfo
from tallerbot.domain.enums import (
    URGENCY_RANK,
    AppointmentStatus,
    BusyKind,
    Channel,
    Intent,
    ServiceType,
    Urgency,
    max_urgency,
)
from tallerbot.domain.models import (
    BusyPeriod,
    ButtonPress,
    InboundMessage,
    MessageClassification,
    TimeSlot,
    UpcomingAppointment,
)

__all__ = [
    "SERVICE_CATALOG",
    "URGENCY_RANK",
    "AppointmentStatus",
    "BusyKind",
    "BusyPeriod",
    "ButtonPress",
    "Channel",
    "InboundMessage",
    "Intent",
    "MessageClassification",
    "ServiceInfo",
    "ServiceType",
    "TimeSlot",
    "UpcomingAppointment",
    "Urgency",
    "max_urgency",
]
