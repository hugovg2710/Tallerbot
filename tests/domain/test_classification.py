from datetime import date, time

import pytest
from pydantic import ValidationError

from tallerbot.domain.enums import Intent, ServiceType, Urgency
from tallerbot.domain.models import MessageClassification


def classify(**overrides) -> MessageClassification:
    fields = {"intent": "greeting", "urgency": "low", "summary": "Saluda"}
    return MessageClassification(**{**fields, **overrides})


# --- required fields and summary (5.2) --------------------------------------


def test_minimal_classification_leaves_optional_fields_empty() -> None:
    c = classify()
    assert (c.service_type, c.plate, c.vehicle_description, c.preferred_date, c.preferred_time) == (None, None, None, None, None)


def test_summary_is_required() -> None:
    with pytest.raises(ValidationError):
        MessageClassification(intent="greeting", urgency="low")  # type: ignore[call-arg]


@pytest.mark.parametrize("field", ["intent", "urgency"])
def test_intent_and_urgency_are_required(field) -> None:
    fields = {"intent": "greeting", "urgency": "low", "summary": "x"}
    del fields[field]
    with pytest.raises(ValidationError):
        MessageClassification(**fields)


def test_summary_is_stripped() -> None:
    assert classify(summary="  Saluda \n").summary == "Saluda"


def test_blank_summary_is_rejected() -> None:
    with pytest.raises(ValidationError):
        classify(summary="   ")


def test_summary_of_200_characters_is_accepted() -> None:
    assert len(classify(summary="a" * 200).summary) == 200


def test_summary_of_201_characters_is_rejected() -> None:
    with pytest.raises(ValidationError):
        classify(summary="a" * 201)


def test_invented_intent_is_rejected() -> None:
    with pytest.raises(ValidationError):
        classify(intent="book")


def test_enum_values_are_normalized_inside_the_model() -> None:
    c = classify(intent=" GREETING ", urgency="High")
    assert (c.intent, c.urgency) == (Intent.GREETING, Urgency.HIGH)


# --- service: optional when classifying, asked later by the flow ------------


def test_booking_without_service_is_kept() -> None:
    assert classify(intent="book_appointment").service_type is None


def test_booking_with_service_is_accepted() -> None:
    assert classify(intent="book_appointment", service_type="brakes").service_type is ServiceType.BRAKES


def test_rescheduling_without_service_is_accepted() -> None:
    assert classify(intent="reschedule_appointment").service_type is None


def test_complaint_without_service_is_accepted() -> None:
    assert classify(intent="complaint").service_type is None


# --- blank optional text becomes "no value" ---------------------------------


def test_blank_plate_and_description_become_none() -> None:
    c = classify(plate="", vehicle_description="   ")
    assert c.plate is None
    assert c.vehicle_description is None


def test_description_is_stripped() -> None:
    assert classify(vehicle_description="  Seat Ibiza ").vehicle_description == "Seat Ibiza"


def test_description_of_200_characters_is_accepted() -> None:
    assert len(classify(vehicle_description="a" * 200).vehicle_description or "") == 200


def test_description_of_201_characters_is_rejected() -> None:
    with pytest.raises(ValidationError):
        classify(vehicle_description="a" * 201)


# --- preferred date and time ------------------------------------------------


def test_only_a_preferred_date() -> None:
    c = classify(preferred_date=date(2026, 12, 3))
    assert (c.preferred_date, c.preferred_time) == (date(2026, 12, 3), None)


def test_only_a_preferred_time() -> None:
    c = classify(preferred_time=time(10, 0))
    assert (c.preferred_date, c.preferred_time) == (None, time(10, 0))


def test_date_and_time_together() -> None:
    c = classify(preferred_date="2026-12-03", preferred_time="10:00")
    assert (c.preferred_date, c.preferred_time) == (date(2026, 12, 3), time(10, 0))


def test_a_past_date_is_accepted_because_the_domain_does_not_read_the_clock() -> None:
    assert classify(preferred_date=date(2000, 1, 1)).preferred_date == date(2000, 1, 1)


# --- JSON schema descriptions (5.3) -----------------------------------------


def test_every_schema_field_has_a_non_empty_description() -> None:
    properties = MessageClassification.model_json_schema()["properties"]
    assert set(properties) == {"intent", "urgency", "summary", "service_type", "plate", "vehicle_description", "preferred_date", "preferred_time"}
    for name, schema in properties.items():
        assert schema.get("description", "").strip(), name


# --- plate (5.4) ------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("1234-bcd", "1234BCD"),
        (" 1234 bcd ", "1234BCD"),
        (" 1234.b c_d! ", "1234BCD"),
        ("1234BCD", "1234BCD"),
        ("M-1234-AB", "M1234AB"),
        ("to 1234 a", "TO1234A"),
        ("M-123456", "M123456"),
    ],
)
def test_plate_is_normalized(raw, expected) -> None:
    assert classify(plate=raw).plate == expected


@pytest.mark.parametrize("plate", ["12AB", "1234ABC", "1234BÑC", "1234BQC", "ABCD123", "12345BCD", "1234BC"])
def test_invalid_plate_is_rejected(plate) -> None:
    with pytest.raises(ValidationError):
        classify(plate=plate)


def test_plate_with_only_separators_becomes_none() -> None:
    assert classify(plate="---").plate is None


# --- preferred time is workshop-local: a zone is dropped ---------------------------------------------


@pytest.mark.parametrize("value", ["10:00+01:00", "10:00Z", "10:00:00+02:00"])
def test_preferred_time_with_a_timezone_loses_the_zone_and_keeps_the_hour(value) -> None:
    assert classify(preferred_time=value).preferred_time == time(10, 0)


def test_preferred_time_without_a_timezone_is_accepted() -> None:
    assert classify(preferred_time="10:00").preferred_time == time(10, 0)


# --- immutability -----------------------------------------------------------


def test_classification_is_immutable() -> None:
    c = classify()
    with pytest.raises(ValidationError):
        c.summary = "Otro"  # type: ignore[misc]
    assert c.summary == "Saluda"
