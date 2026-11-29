import itertools
import json

import pytest
from pydantic import BaseModel, ValidationError

from tallerbot.domain.enums import (
    URGENCY_RANK,
    AppointmentStatus,
    Channel,
    Intent,
    ServiceType,
    Urgency,
    max_urgency,
)

EXPECTED_VALUES = {
    Channel: {"telegram"},
    Intent: {
        "book_appointment",
        "check_appointment",
        "reschedule_appointment",
        "cancel_appointment",
        "technical_question",
        "quote_request",
        "vehicle_status",
        "workshop_info",
        "complaint",
        "greeting",
        "other",
    },
    Urgency: {"low", "medium", "high", "critical"},
    ServiceType: {"oil_change", "maintenance", "brakes", "tyres", "diagnosis", "electrical", "air_conditioning", "spark_plugs", "suspension", "wheel_alignment", "pre_itv", "other"},
    AppointmentStatus: {"confirmed", "cancelled"},
}

INVALID_VALUES = [
    (Channel, "telegarm"),
    (Intent, "book"),
    (Urgency, "urgent"),
    (ServiceType, "painting"),
    (AppointmentStatus, "completed"),
]


@pytest.mark.parametrize(("enum_cls", "expected"), EXPECTED_VALUES.items())
def test_lists_are_exactly_the_expected_values(enum_cls, expected) -> None:
    assert {member.value for member in enum_cls} == expected


def test_known_value_is_built_from_text() -> None:
    assert Intent("book_appointment") is Intent.BOOK_APPOINTMENT


@pytest.mark.parametrize(("enum_cls", "value"), INVALID_VALUES)
def test_unknown_value_is_rejected(enum_cls, value) -> None:
    with pytest.raises(ValueError):
        enum_cls(value)


def test_case_is_ignored() -> None:
    assert Urgency("HIGH") is Urgency.HIGH


def test_surrounding_whitespace_is_ignored() -> None:
    assert ServiceType(" brakes ") is ServiceType.BRAKES
    assert ServiceType("\tbrakes\n") is ServiceType.BRAKES


def test_normalization_does_not_accept_invalid_values() -> None:
    with pytest.raises(ValueError):
        Urgency(" URGENT ")


def test_normalization_works_inside_a_pydantic_model() -> None:
    class Holder(BaseModel):
        urgency: Urgency

    assert Holder(urgency="High").urgency is Urgency.HIGH  # type: ignore[arg-type]
    assert Holder.model_validate_json('{"urgency": " HIGH "}').urgency is Urgency.HIGH
    with pytest.raises(ValidationError):
        Holder(urgency="urgent")  # type: ignore[arg-type]


def test_value_equals_its_text() -> None:
    assert Urgency.HIGH == "high"
    assert str(Urgency.HIGH) == "high"


def test_value_serializes_to_json_as_text() -> None:
    class Holder(BaseModel):
        urgency: Urgency

    assert json.loads(Holder(urgency=Urgency.HIGH).model_dump_json()) == {"urgency": "high"}


def test_urgency_rank_does_not_follow_alphabetical_order() -> None:
    assert "high" < "low"  # the trap: text order
    assert URGENCY_RANK[Urgency.HIGH] > URGENCY_RANK[Urgency.LOW]


def test_urgency_rank_orders_low_to_critical() -> None:
    ordered = sorted(Urgency, key=URGENCY_RANK.__getitem__)
    assert ordered == [Urgency.LOW, Urgency.MEDIUM, Urgency.HIGH, Urgency.CRITICAL]


def test_every_urgency_has_a_rank() -> None:
    assert set(URGENCY_RANK) == set(Urgency)


@pytest.mark.parametrize(("a", "b"), [(Urgency.HIGH, Urgency.CRITICAL), (Urgency.CRITICAL, Urgency.HIGH)])
def test_max_urgency_does_not_depend_on_argument_order(a, b) -> None:
    assert max_urgency(a, b) is Urgency.CRITICAL


def test_max_urgency_low_and_medium_fails_with_alphabetical_order() -> None:
    assert max_urgency(Urgency.LOW, Urgency.MEDIUM) is Urgency.MEDIUM


def test_max_urgency_of_equal_urgencies() -> None:
    assert max_urgency(Urgency.MEDIUM, Urgency.MEDIUM) is Urgency.MEDIUM


@pytest.mark.parametrize(("a", "b"), list(itertools.product(Urgency, repeat=2)))
def test_max_urgency_for_all_16_pairs(a, b) -> None:
    expected = a if URGENCY_RANK[a] >= URGENCY_RANK[b] else b
    assert max_urgency(a, b) is expected


def test_urgency_rank_cannot_be_modified() -> None:
    with pytest.raises(TypeError):
        URGENCY_RANK[Urgency.LOW] = 5  # type: ignore[index]
    assert URGENCY_RANK[Urgency.LOW] == 0
