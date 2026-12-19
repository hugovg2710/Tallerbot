"""Data models that travel between layers."""

from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated, Self
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from tallerbot.domain.enums import AppointmentStatus, BusyKind, Channel, Intent, ServiceType, Urgency


class TimeSlot(BaseModel):
    """A slot: a start time with time zone plus an estimated duration.

    The end is derived (``start + duration``). Interval is half-open: it includes
    its start and excludes its end, so back-to-back slots do not overlap.
    """

    model_config = ConfigDict(frozen=True)

    start: AwareDatetime
    duration: timedelta = Field(gt=timedelta(0))

    @property
    def end(self) -> datetime:
        """Estimated end, in the same time zone as the start.

        Added over UTC: adding a timedelta to a zone-aware datetime uses wall-clock
        time, which is wrong on the two nights a year the clocks change.
        """
        end_utc = self.start.astimezone(UTC) + self.duration
        return end_utc.astimezone(self.start.tzinfo)

    def overlaps(self, other: "TimeSlot") -> bool:
        """True if both slots share any instant (compared in UTC, never wall-clock)."""
        start, end = self.start.astimezone(UTC), self.start.astimezone(UTC) + self.duration
        other_start, other_end = other.start.astimezone(UTC), other.start.astimezone(UTC) + other.duration
        return start < other_end and other_start < end


def _blank_to_none(value: object) -> object:
    """Treat an empty or whitespace-only string as "no value"."""
    if isinstance(value, str) and not value.strip():
        return None
    return value


def _normalize_plate(value: object) -> object:
    """Drop every non-alphanumeric character and upper-case ("1234-bcd" -> "1234BCD")."""
    if isinstance(value, str):
        return "".join(char for char in value if char.isalnum()).upper() or None
    return value


# Spanish plates, already normalized: current (since 2000: four digits and three
# consonants, no vowels, Ñ or Q), provincial (1971-2000: 1-2 province letters,
# four digits, 1-2 letters) and older (before 1971: 1-2 letters, 4-6 digits).
_PLATE_PATTERN = r"^(?:[0-9]{4}[BCDFGHJKLMNPRSTVWXYZ]{3}|[A-Z]{1,2}[0-9]{4}[A-Z]{1,2}|[A-Z]{1,2}[0-9]{4,6})$"

Identifier = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
MessageText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
Summary = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
OptionalName = Annotated[Annotated[str, StringConstraints(strip_whitespace=True)] | None, BeforeValidator(_blank_to_none)]
OptionalDescription = Annotated[Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None, BeforeValidator(_blank_to_none)]
OptionalPlate = Annotated[Annotated[str, StringConstraints(pattern=_PLATE_PATTERN)] | None, BeforeValidator(_normalize_plate)]


class InboundMessage(BaseModel):
    """A customer message as the channel adapter hands it to the core (channel-agnostic)."""

    model_config = ConfigDict(frozen=True)

    channel: Channel
    chat_id: Identifier
    external_id: Identifier
    text: MessageText
    sender_name: OptionalName = None
    received_at: AwareDatetime


class ButtonPress(BaseModel):
    """A press on an inline button, as the channel adapter hands it to the core.

    ``message_id`` is the message that carried the button: the core needs it to
    remove the buttons or edit that message.
    """

    model_config = ConfigDict(frozen=True)

    channel: Channel
    chat_id: Identifier
    external_id: Identifier
    message_id: Identifier
    data: Identifier
    received_at: AwareDatetime


class MessageClassification(BaseModel):
    """What the classifier (LLM) understood from a message. It only interprets."""

    model_config = ConfigDict(frozen=True)

    intent: Intent = Field(description="Qué quiere el cliente: pedir cita, consultar una cita, una duda técnica, un presupuesto, etc.")
    urgency: Urgency = Field(description="Urgencia del problema: low (mantenimiento), medium (conviene revisar pronto), high (no se debería usar el coche) o critical (peligro al circular).")
    summary: Summary = Field(description="Resumen del mensaje en una frase de hasta 200 caracteres.")
    service_type: ServiceType | None = Field(
        default=None,
        description="Servicio que el cliente pide expresamente al solicitar una cita. Vacío en cualquier otro caso (una duda técnica, un síntoma o una queja no piden servicio, aunque se deduzca cuál haría falta) y si pide cita sin decirlo.",
    )
    plate: OptionalPlate = Field(default=None, description="Matrícula española del vehículo (actual, como 1234BCD, o antigua, como M1234AB), si el cliente la menciona.")
    vehicle_description: OptionalDescription = Field(default=None, description="Marca, modelo o descripción del vehículo si el cliente la da (hasta 200 caracteres).")
    preferred_date: date | None = Field(default=None, description="Día que prefiere el cliente para la cita, si lo dice (solo la fecha, sin hora).")
    preferred_time: time | None = Field(default=None, description="Hora que prefiere el cliente, hora local del taller (Europe/Madrid) y sin zona horaria, si la dice.")

    @field_validator("preferred_time")
    @classmethod
    def _drop_timezone(cls, value: time | None) -> time | None:
        """The preferred time is workshop-local (Europe/Madrid): a zone the model adds is dropped, the hour is kept.

        Rejecting it would lose the whole classification (type and urgency) over a formatting detail.
        """
        if value is not None and value.tzinfo is not None:
            return value.replace(tzinfo=None)
        return value


class _Period(BaseModel):
    """Half-open period [start, end) between two instants."""

    model_config = ConfigDict(frozen=True)

    start: AwareDatetime
    end: AwareDatetime

    @model_validator(mode="after")
    def _end_after_start(self) -> Self:
        """Compared in UTC: two datetimes in the same zone are compared by wall clock."""
        if self.end.astimezone(UTC) <= self.start.astimezone(UTC):
            raise ValueError("el fin debe ser posterior al inicio")
        return self


class BusyPeriod(_Period):
    """A stretch of a mechanic's agenda that is taken, and why."""

    kind: BusyKind


class UpcomingAppointment(_Period):
    """A confirmed appointment of a customer, ready to be shown."""

    appointment_id: int
    service_name: Identifier


class BookedAppointment(_Period):
    """An appointment as the booking rules need it: when it is and whether it still stands."""

    appointment_id: int
    status: AppointmentStatus


class StoredOffer(BaseModel):
    """The slots offered to a customer, as saved. The position of a slot is its button."""

    model_config = ConfigDict(frozen=True)

    id: UUID
    customer_id: int
    chat_id: Identifier
    service: ServiceType
    urgency: Urgency
    slots: tuple[TimeSlot, ...]
    expires_at: AwareDatetime
    consumed_at: AwareDatetime | None
