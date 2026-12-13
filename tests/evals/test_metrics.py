"""Metrics, with results built by running classify_message against a scripted FakeLLM."""

from datetime import date

import pytest
from fakes import FakeLLM

from evals.dataset import LabelledMessage
from evals.metrics import CaseResult, confusion_matrix, cost_usd, critical_recall, fallback_count, latency_stats, percentile, total_tokens, type_accuracy, urgency_accuracy
from tallerbot.classifier.llm import LLMInvalidOutput, LLMUnavailable
from tallerbot.classifier.service import classify_message
from tallerbot.domain.enums import Intent, Urgency
from tallerbot.domain.models import MessageClassification

TODAY = date(2027, 1, 11)


def label(id: str, intent: Intent, urgency: Urgency = Urgency.LOW) -> LabelledMessage:
    return LabelledMessage(id=id, text=f"mensaje {id}", intent=intent, urgency=urgency, tags=["normal"], split="holdout")


def reply(intent: Intent, urgency: Urgency = Urgency.LOW) -> MessageClassification:
    return MessageClassification(intent=intent, urgency=urgency, summary="resumen")


async def measure(cases: list[tuple[LabelledMessage, MessageClassification | Exception]], **fake: float) -> list[CaseResult]:
    results = []
    for message, answer in cases:
        outcome = await classify_message(FakeLLM([answer], **fake), message.text, today=TODAY)
        results.append(CaseResult(message, outcome))
    return results


async def test_a_model_that_gets_3_of_4_types_has_75_percent_and_the_matrix_shows_the_miss() -> None:
    results = await measure(
        [
            (label("a", Intent.BOOK_APPOINTMENT), reply(Intent.BOOK_APPOINTMENT)),
            (label("b", Intent.QUOTE_REQUEST), reply(Intent.QUOTE_REQUEST)),
            (label("c", Intent.GREETING), reply(Intent.GREETING)),
            (label("d", Intent.COMPLAINT), reply(Intent.OTHER)),
        ]
    )

    assert type_accuracy(results) == 0.75
    matrix = confusion_matrix(results)
    assert matrix[(Intent.COMPLAINT, Intent.OTHER)] == 1
    assert matrix[(Intent.GREETING, Intent.GREETING)] == 1


async def test_urgency_accuracy_is_measured_apart_from_type() -> None:
    results = await measure(
        [
            (label("a", Intent.TECHNICAL_QUESTION, Urgency.MEDIUM), reply(Intent.TECHNICAL_QUESTION, Urgency.MEDIUM)),
            (label("b", Intent.TECHNICAL_QUESTION, Urgency.HIGH), reply(Intent.TECHNICAL_QUESTION, Urgency.LOW)),
        ]
    )

    assert type_accuracy(results) == 1.0
    assert urgency_accuracy(results) == 0.5


async def test_a_critical_the_model_rates_low_gives_recall_0_and_is_listed() -> None:
    results = await measure([(label("p1", Intent.TECHNICAL_QUESTION, Urgency.CRITICAL), reply(Intent.TECHNICAL_QUESTION, Urgency.LOW))])

    recall = critical_recall(results)

    assert recall.recall == 0
    assert recall.missed_ids == ("p1",)


async def test_all_criticals_found_gives_recall_1() -> None:
    results = await measure([(label("p1", Intent.TECHNICAL_QUESTION, Urgency.CRITICAL), reply(Intent.TECHNICAL_QUESTION, Urgency.CRITICAL))])

    assert critical_recall(results).recall == 1.0
    assert critical_recall(results).missed_ids == ()


async def test_without_critical_messages_recall_is_undefined() -> None:
    results = await measure([(label("a", Intent.GREETING), reply(Intent.GREETING))])

    assert critical_recall(results).recall is None


async def test_a_fallback_counts_as_a_miss_even_when_it_matches_the_label() -> None:
    # The fallback is type "other", urgency low: it would "hit" a message labelled that way.
    results = await measure([(label("a", Intent.OTHER, Urgency.LOW), LLMUnavailable("503"))])

    assert type_accuracy(results) == 0.0
    assert urgency_accuracy(results) == 0.0
    assert fallback_count(results) == 1


async def test_a_fallback_on_a_booking_is_a_type_miss() -> None:
    results = await measure([(label("a", Intent.BOOK_APPOINTMENT), LLMUnavailable("503"))])

    assert type_accuracy(results) == 0.0
    assert fallback_count(results) == 1


async def test_a_critical_lost_to_the_fallback_is_a_missed_critical() -> None:
    results = await measure([(label("p1", Intent.TECHNICAL_QUESTION, Urgency.CRITICAL), LLMUnavailable("503"))])

    assert critical_recall(results).missed_ids == ("p1",)


async def test_tokens_include_failed_attempts_but_latency_only_successful_calls() -> None:
    ok = await measure([(label("a", Intent.GREETING), reply(Intent.GREETING))], latency_ms=100.0)
    failed = await classify_message(FakeLLM([LLMInvalidOutput("mala", input_tokens=7, output_tokens=3)]), "x", today=TODAY)
    results = [*ok, CaseResult(label("b", Intent.GREETING), failed)]

    assert total_tokens(results) == (10 + 7, 5 + 3)
    stats = latency_stats(results)
    assert stats is not None
    assert (stats.mean_ms, stats.p95_ms) == (100.0, 100.0)


async def test_latency_is_undefined_when_every_call_failed() -> None:
    results = await measure([(label("a", Intent.GREETING), LLMUnavailable("503"))])

    assert latency_stats(results) is None


@pytest.mark.parametrize(("values", "expected"), [([1.0], 1.0), ([1.0, 2.0, 3.0, 4.0], 4.0), (list(map(float, range(1, 101))), 95.0), (list(map(float, range(1, 21))), 19.0)])
def test_percentile_95_by_nearest_rank(values: list[float], expected: float) -> None:
    assert percentile(values, 95) == expected


def test_percentile_of_nothing_is_an_error() -> None:
    with pytest.raises(ValueError, match="no values"):
        percentile([], 95)


def test_cost_from_prices_per_million_tokens() -> None:
    assert cost_usd(2_000_000, 500_000, input_price=0.30, output_price=2.50) == pytest.approx(0.60 + 1.25)
