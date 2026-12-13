"""classify_message with a scripted model: what it returns and what code enforces on top of it."""

from datetime import date, time

import pytest
from fakes import FakeLLM

from tallerbot.classifier.llm import LLMError, LLMInvalidOutput, LLMRateLimited, LLMUnavailable
from tallerbot.classifier.service import classify_message
from tallerbot.domain.enums import Intent, ServiceType, Urgency
from tallerbot.domain.models import MessageClassification

TODAY = date(2027, 1, 11)


def answer(intent: Intent, urgency: Urgency = Urgency.LOW, service: ServiceType | None = None) -> MessageClassification:
    return MessageClassification(intent=intent, urgency=urgency, summary="resumen", service_type=service)


async def test_a_normal_message_returns_the_models_classification() -> None:
    fake = FakeLLM([answer(Intent.BOOK_APPOINTMENT, Urgency.LOW, ServiceType.OIL_CHANGE)])

    outcome = await classify_message(fake, "quería cita para cambiar el aceite la semana que viene", today=TODAY)

    assert outcome.model_answered is True
    assert outcome.classification.intent is Intent.BOOK_APPOINTMENT
    assert outcome.classification.urgency is Urgency.LOW
    assert outcome.model == "fake-model"
    assert (outcome.input_tokens, outcome.output_tokens, outcome.latency_ms) == (10, 5, 1.0)


async def test_the_model_gets_the_prompt_for_today_and_the_delimited_message() -> None:
    fake = FakeLLM([answer(Intent.OTHER)])

    await classify_message(fake, "hola", today=TODAY)

    call = fake.calls[0]
    assert "11/01/2027" in call.system
    assert call.user == "<mensaje>\nhola\n</mensaje>"
    assert call.schema is MessageClassification


async def test_the_urgency_is_the_models_with_no_rule_changing_it() -> None:
    fake = FakeLLM([answer(Intent.TECHNICAL_QUESTION, Urgency.HIGH)])

    outcome = await classify_message(fake, "el coche no arranca", today=TODAY)

    assert outcome.classification.urgency is Urgency.HIGH


@pytest.mark.parametrize("urgency", list(Urgency))
async def test_it_never_raises_or_lowers_the_urgency(urgency: Urgency) -> None:
    fake = FakeLLM([answer(Intent.TECHNICAL_QUESTION, urgency)])

    outcome = await classify_message(fake, "sale humo del escape pero es normal en días fríos", today=TODAY)

    assert outcome.classification.urgency is urgency


async def test_a_symptom_does_not_keep_a_service_the_model_deduced() -> None:
    fake = FakeLLM([answer(Intent.TECHNICAL_QUESTION, Urgency.MEDIUM, ServiceType.BRAKES)])

    outcome = await classify_message(fake, "me pita el coche al frenar", today=TODAY)

    assert outcome.classification.intent is Intent.TECHNICAL_QUESTION
    assert outcome.classification.service_type is None
    assert outcome.classification.urgency is Urgency.MEDIUM


async def test_a_booking_keeps_its_service() -> None:
    fake = FakeLLM([answer(Intent.BOOK_APPOINTMENT, service=ServiceType.OIL_CHANGE)])

    outcome = await classify_message(fake, "quiero cita para cambiar el aceite", today=TODAY)

    assert outcome.classification.service_type is ServiceType.OIL_CHANGE


async def test_a_booking_without_service_stays_without_service() -> None:
    fake = FakeLLM([answer(Intent.BOOK_APPOINTMENT)])

    outcome = await classify_message(fake, "quiero pedir cita", today=TODAY)

    assert outcome.classification.intent is Intent.BOOK_APPOINTMENT
    assert outcome.classification.service_type is None


@pytest.mark.parametrize("error", [LLMUnavailable("503"), LLMRateLimited("429"), LLMInvalidOutput("vacío"), LLMError("401 clave rechazada")])
async def test_when_the_model_fails_the_fallback_is_returned_and_flagged(error: LLMError) -> None:
    outcome = await classify_message(FakeLLM([error]), "hola", today=TODAY)

    assert outcome.model_answered is False
    assert outcome.classification.intent is Intent.OTHER
    assert outcome.classification.urgency is Urgency.LOW
    assert outcome.model is None


async def test_the_fallback_summary_never_contains_the_customers_text() -> None:
    outcome = await classify_message(FakeLLM([LLMUnavailable("503")]), "me sale humo del capó, matrícula 1234BCD", today=TODAY)

    assert "humo" not in outcome.classification.summary
    assert "1234BCD" not in outcome.classification.summary


async def test_an_invalid_output_keeps_the_tokens_it_cost() -> None:
    outcome = await classify_message(FakeLLM([LLMInvalidOutput("no valida", input_tokens=120, output_tokens=30)]), "hola", today=TODAY)

    assert (outcome.input_tokens, outcome.output_tokens) == (120, 30)


async def test_the_error_type_is_logged_without_the_message(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level("WARNING"):
        await classify_message(FakeLLM([LLMUnavailable("503")]), "texto secreto del cliente", today=TODAY)

    assert "LLMUnavailable" in caplog.text
    assert "texto secreto" not in caplog.text


def with_date(day: date | None, at: time | None = None) -> MessageClassification:
    return MessageClassification(intent=Intent.BOOK_APPOINTMENT, urgency=Urgency.LOW, summary="resumen", preferred_date=day, preferred_time=at)


@pytest.mark.parametrize("day", [date(2027, 1, 10), date(2027, 3, 13)])
async def test_a_date_in_the_past_or_beyond_60_days_is_dropped(day: date) -> None:
    outcome = await classify_message(FakeLLM([with_date(day)]), "cita", today=TODAY)

    assert outcome.classification.preferred_date is None
    assert outcome.classification.intent is Intent.BOOK_APPOINTMENT


@pytest.mark.parametrize("day", [date(2027, 1, 11), date(2027, 3, 12)])
async def test_both_ends_of_the_range_are_kept(day: date) -> None:
    outcome = await classify_message(FakeLLM([with_date(day)]), "cita", today=TODAY)

    assert outcome.classification.preferred_date == day


async def test_a_dropped_date_keeps_the_preferred_time() -> None:
    outcome = await classify_message(FakeLLM([with_date(date(2027, 1, 10), time(17, 30))]), "cita", today=TODAY)

    assert outcome.classification.preferred_date is None
    assert outcome.classification.preferred_time == time(17, 30)
