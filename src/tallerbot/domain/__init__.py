"""Booking domain: closed value lists, catalog and data models (no infrastructure)."""

from tallerbot.domain.catalog import SERVICE_CATALOG, ServiceInfo
from tallerbot.domain.enums import (
    URGENCY_RANK,
    AppointmentStatus,
    Channel,
    Intent,
    ServiceType,
    Urgency,
    max_urgency,
)
from tallerbot.domain.models import (
    ButtonPress,
    InboundMessage,
    MessageClassification,
    TimeSlot,
)

__all__ = [
    "SERVICE_CATALOG",
    "URGENCY_RANK",
    "AppointmentStatus",
    "ButtonPress",
    "Channel",
    "InboundMessage",
    "Intent",
    "MessageClassification",
    "ServiceInfo",
    "ServiceType",
    "TimeSlot",
    "Urgency",
    "max_urgency",
]
