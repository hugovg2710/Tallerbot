"""Pure functions that turn classifier results into numbers. No model calls, no I/O."""

import math
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from evals.dataset import LabelledMessage
from tallerbot.classifier.service import ClassificationOutcome
from tallerbot.domain.enums import Intent, Urgency


@dataclass(frozen=True)
class CaseResult:
    """What the classifier returned for one labelled message."""

    message: LabelledMessage
    outcome: ClassificationOutcome

    @property
    def type_correct(self) -> bool:
        """A fallback never counts as a hit, even if its type happens to match the label."""
        return self.outcome.model_answered and self.outcome.classification.intent is self.message.intent

    @property
    def urgency_correct(self) -> bool:
        return self.outcome.model_answered and self.outcome.classification.urgency is self.message.urgency


@dataclass(frozen=True)
class CriticalRecall:
    """How many critical messages the model flagged as critical, and the ones it missed."""

    recall: float | None  # None: there were no critical messages to find
    missed_ids: tuple[str, ...]


@dataclass(frozen=True)
class LatencyStats:
    mean_ms: float
    p95_ms: float


def type_accuracy(results: Sequence[CaseResult]) -> float:
    """Share of messages whose type is right (0.0 for no messages)."""
    return _share(sum(result.type_correct for result in results), len(results))


def urgency_accuracy(results: Sequence[CaseResult]) -> float:
    """Share of messages whose urgency is right (0.0 for no messages)."""
    return _share(sum(result.urgency_correct for result in results), len(results))


def confusion_matrix(results: Sequence[CaseResult]) -> Counter[tuple[Intent, Intent]]:
    """Counts of (expected type, returned type). The fallback appears as the type it returned."""
    return Counter((result.message.intent, result.outcome.classification.intent) for result in results)


def critical_recall(results: Sequence[CaseResult]) -> CriticalRecall:
    """Of the messages labelled critical, how many the model answered as critical. A fallback is a miss."""
    critical = [result for result in results if result.message.urgency is Urgency.CRITICAL]
    missed = tuple(result.message.id for result in critical if not result.urgency_correct)
    recall = None if not critical else (len(critical) - len(missed)) / len(critical)
    return CriticalRecall(recall=recall, missed_ids=missed)


def fallback_count(results: Sequence[CaseResult]) -> int:
    """Messages for which the model gave no usable answer."""
    return sum(not result.outcome.model_answered for result in results)


def total_tokens(results: Sequence[CaseResult]) -> tuple[int, int]:
    """(input, output) tokens, including those of failed attempts: the provider bills them too."""
    return sum(result.outcome.input_tokens for result in results), sum(result.outcome.output_tokens for result in results)


def latency_stats(results: Sequence[CaseResult]) -> LatencyStats | None:
    """Mean and 95th percentile of the calls that worked; None if none did."""
    latencies = [result.outcome.latency_ms for result in results if result.outcome.model_answered and result.outcome.latency_ms is not None]
    if not latencies:
        return None
    return LatencyStats(mean_ms=sum(latencies) / len(latencies), p95_ms=percentile(latencies, 95))


def percentile(values: Sequence[float], percent: float) -> float:
    """Nearest-rank percentile: the smallest value that covers ``percent`` % of the data."""
    if not values:
        raise ValueError("no values")
    ordered = sorted(values)
    rank = max(1, math.ceil(percent / 100 * len(ordered)))
    return ordered[rank - 1]


def cost_usd(input_tokens: int, output_tokens: int, *, input_price: float, output_price: float) -> float:
    """Cost in dollars from prices per million tokens."""
    return (input_tokens * input_price + output_tokens * output_price) / 1_000_000


def _share(hits: int, total: int) -> float:
    return hits / total if total else 0.0
