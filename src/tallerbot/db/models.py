"""ORM models: the tables of sql/schema_draft.sql, with the same constraint names.

Primary and foreign keys have no explicit name, as in the SQL: PostgreSQL gives
them the same one in both cases (``<table>_pkey``, ``<table>_<column>_fkey``).
"""

from datetime import date, datetime, time
from enum import StrEnum
from typing import Annotated, Any
from uuid import UUID

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Identity, SmallInteger, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB, TSTZRANGE, ExcludeConstraint, Range
from sqlalchemy.orm import Mapped, mapped_column

from tallerbot.db.base import Base
from tallerbot.domain.enums import AppointmentStatus, Channel, Intent, ServiceType, Urgency

BigIntKey = Annotated[int, mapped_column(BigInteger, Identity(always=True), primary_key=True)]
CreatedAt = Annotated[datetime, mapped_column(server_default=func.now())]
Period = Annotated[Range[datetime], mapped_column(TSTZRANGE)]

# Bounded, not empty and [): an unbounded period would block the mechanic forever.
_VALID_PERIOD = "NOT isempty(period) AND NOT lower_inf(period) AND NOT upper_inf(period) AND isfinite(lower(period)) AND isfinite(upper(period)) AND lower_inc(period) AND NOT upper_inc(period)"


def _one_of(column: str, values: type[StrEnum]) -> str:
    """SQL condition for a closed list, taken from the domain enum."""
    allowed = ", ".join(f"'{member.value}'" for member in values)
    return f"{column} IN ({allowed})"


# --- mechanics and their availability -----------------------------------------


class Mechanic(Base):
    """A mechanic, who manages the agenda from a Telegram chat."""

    __tablename__ = "mechanics"
    __table_args__ = (UniqueConstraint("telegram_chat_id", name="mechanics_telegram_chat_id_key"),)

    id: Mapped[BigIntKey]
    name: Mapped[str]
    telegram_chat_id: Mapped[str]
    active: Mapped[bool] = mapped_column(server_default=text("true"))


# Opening and closing on a quarter hour, without seconds (900 s = 15 min).
_QUARTER_HOUR = "EXTRACT(epoch FROM start_time) % 900 = 0 AND EXTRACT(epoch FROM end_time) % 900 = 0"
# There is no range of times: the window is taken to a fixed date; '[)' lets windows be back to back.
_WINDOW_RANGE = "tsrange(DATE '2000-01-03' + start_time, DATE '2000-01-03' + end_time, '[)')"


class WorkingHours(Base):
    """A weekly working stretch, in wall-clock time (0 = Monday)."""

    __tablename__ = "working_hours"
    __table_args__ = (
        CheckConstraint("weekday BETWEEN 0 AND 6", name="working_hours_weekday_valid"),
        CheckConstraint("start_time < end_time", name="working_hours_order"),
        CheckConstraint(_QUARTER_HOUR, name="working_hours_quarter_hour"),
        ExcludeConstraint(("mechanic_id", "="), ("weekday", "="), (text(_WINDOW_RANGE), "&&"), using="gist", name="working_hours_no_overlap"),
    )

    id: Mapped[BigIntKey]
    mechanic_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("mechanics.id", ondelete="RESTRICT"))
    weekday: Mapped[int] = mapped_column(SmallInteger)
    start_time: Mapped[time]
    end_time: Mapped[time]


class WorkshopClosure(Base):
    """A calendar day on which the whole workshop is closed."""

    __tablename__ = "workshop_closures"

    day: Mapped[date] = mapped_column(primary_key=True)
    reason: Mapped[str | None]


class AgendaBlock(Base):
    """A period in which a mechanic does not take appointments."""

    __tablename__ = "agenda_blocks"
    __table_args__ = (CheckConstraint(_VALID_PERIOD, name="agenda_blocks_period_valid"),)

    id: Mapped[BigIntKey]
    mechanic_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("mechanics.id", ondelete="RESTRICT"))
    period: Mapped[Period]
    reason: Mapped[str | None]


# --- catalog, customers and vehicles ------------------------------------------


class ServiceTypeRow(Base):
    """A service of the catalog. Only ``other`` has no duration."""

    __tablename__ = "service_types"
    __table_args__ = (
        CheckConstraint(_one_of("code", ServiceType), name="service_types_code_valid"),
        # Without IS NOT NULL, a NULL duration would make the CHECK NULL, and NULL passes.
        CheckConstraint(
            "(code = 'other' AND duration_minutes IS NULL) OR (code <> 'other' AND duration_minutes IS NOT NULL AND duration_minutes > 0 AND duration_minutes % 30 = 0)",
            name="service_types_duration_valid",
        ),
    )

    code: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    duration_minutes: Mapped[int | None]


class Customer(Base):
    """A customer, identified by a Telegram chat."""

    __tablename__ = "customers"
    __table_args__ = (UniqueConstraint("telegram_chat_id", name="customers_telegram_chat_id_key"),)

    id: Mapped[BigIntKey]
    name: Mapped[str]
    telegram_chat_id: Mapped[str]
    phone: Mapped[str | None]
    created_at: Mapped[CreatedAt]


class Vehicle(Base):
    """A customer's vehicle."""

    __tablename__ = "vehicles"
    __table_args__ = (UniqueConstraint("plate", name="vehicles_plate_key"),)

    id: Mapped[BigIntKey]
    customer_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("customers.id", ondelete="RESTRICT"))
    plate: Mapped[str]
    make: Mapped[str | None]
    model: Mapped[str | None]


# --- appointments and offers --------------------------------------------------


class Appointment(Base):
    """An appointment. The exclusion constraint forbids overlaps between confirmed ones."""

    __tablename__ = "appointments"
    __table_args__ = (
        CheckConstraint(_one_of("status", AppointmentStatus), name="appointments_status_valid"),
        CheckConstraint(_one_of("urgency", Urgency), name="appointments_urgency_valid"),
        UniqueConstraint("idempotency_key", name="appointments_idempotency_key_key"),
        CheckConstraint(_VALID_PERIOD, name="appointments_period_valid"),
        ExcludeConstraint(("mechanic_id", "="), ("period", "&&"), using="gist", where=text("status = 'confirmed'"), name="appointments_no_overlap"),
    )

    id: Mapped[BigIntKey]
    mechanic_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("mechanics.id", ondelete="RESTRICT"))
    customer_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("customers.id", ondelete="RESTRICT"))
    vehicle_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("vehicles.id", ondelete="RESTRICT"))
    service_type: Mapped[str] = mapped_column(ForeignKey("service_types.code", ondelete="RESTRICT"))
    period: Mapped[Period]
    status: Mapped[str] = mapped_column(server_default=text("'confirmed'"))
    urgency: Mapped[str]
    summary: Mapped[str | None]
    idempotency_key: Mapped[str | None]
    created_at: Mapped[CreatedAt]


class BookingOffer(Base):
    """Slots offered to a customer. The UUID travels in the buttons, so it must not be guessable."""

    __tablename__ = "booking_offers"
    __table_args__ = (CheckConstraint(_one_of("urgency", Urgency), name="booking_offers_urgency_valid"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    customer_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("customers.id", ondelete="RESTRICT"))
    chat_id: Mapped[str]
    service_type: Mapped[str] = mapped_column(ForeignKey("service_types.code", ondelete="RESTRICT"))
    urgency: Mapped[str]
    slots: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    expires_at: Mapped[datetime]
    consumed_at: Mapped[datetime | None]
    created_at: Mapped[CreatedAt]


# --- messages and inbound events ----------------------------------------------


class Message(Base):
    """An inbound message, or an outbound one that was sent successfully."""

    __tablename__ = "messages"
    __table_args__ = (
        CheckConstraint(_one_of("channel", Channel), name="messages_channel_valid"),
        CheckConstraint("direction IN ('in', 'out')", name="messages_direction_valid"),
        CheckConstraint("char_length(text) BETWEEN 1 AND 2000", name="messages_text_length"),
        CheckConstraint(_one_of("intent", Intent), name="messages_intent_valid"),
        CheckConstraint(_one_of("urgency", Urgency), name="messages_urgency_valid"),
        UniqueConstraint("channel", "direction", "external_id", name="messages_channel_direction_external_id_key"),
    )

    id: Mapped[BigIntKey]
    channel: Mapped[str]
    chat_id: Mapped[str]
    direction: Mapped[str]
    external_id: Mapped[str]
    text: Mapped[str]
    intent: Mapped[str | None]
    urgency: Mapped[str | None]
    created_at: Mapped[CreatedAt]


class InboundEvent(Base):
    """A received event. Its primary key is the deduplication."""

    __tablename__ = "inbound_events"
    __table_args__ = (CheckConstraint(_one_of("channel", Channel), name="inbound_events_channel_valid"),)

    channel: Mapped[str] = mapped_column(primary_key=True)
    event_id: Mapped[str] = mapped_column(primary_key=True)
    status: Mapped[str]
    received_at: Mapped[CreatedAt]
    processed_at: Mapped[datetime | None]
    error: Mapped[str | None]
