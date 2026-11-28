from enum import StrEnum


class Intent(StrEnum):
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


class Urgency(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


# TODO(human) 1.1: quitar los dos print de abajo y añadir ServiceType
#   (oil_change, maintenance, brakes, tyres, diagnosis, electrical,
#   air_conditioning, pre_itv, other) y AppointmentStatus (confirmed, cancelled),
#   ambos StrEnum con miembros en MAYÚSCULAS y valores en minúsculas.
# TODO(human) 1.2: URGENCY_RANK: dict[Urgency, int] estrictamente creciente
#   (low < medium < high < critical) y max_urgency(a: Urgency, b: Urgency) -> Urgency
#   que usa la tabla, no max() ni <. Casos: (LOW, HIGH) -> HIGH, (HIGH, MEDIUM) y
#   (MEDIUM, HIGH) -> HIGH, (MEDIUM, MEDIUM) -> MEDIUM.
print(Urgency.HIGH == "high")  # True: un StrEnum es un str
print(Urgency.HIGH < Urgency.LOW)  # True (!): compara cadenas, "h" < "l"
