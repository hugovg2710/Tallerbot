"""Measure the classifier with the real model against the labelled set.

Run: uv run --env-file .env python -m evals.run [--pause SECONDS] [--input-price USD --output-price USD]
Prices are dollars per million tokens and are not stored in the repository because they change.
It calls the real model (and bills it): CI never runs it. Exit code 1 if the holdout misses a target.
"""

import argparse
import asyncio
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from evals.dataset import DATASET_PATH, LabelledMessage, load_dataset
from evals.metrics import CaseResult, confusion_matrix, cost_usd, critical_recall, fallback_count, latency_stats, total_tokens, type_accuracy, urgency_accuracy
from tallerbot.classifier.llm import LLMClient
from tallerbot.classifier.prompt import WORKSHOP_ZONE_NAME
from tallerbot.classifier.service import classify_message
from tallerbot.domain.enums import Intent

REPORTS_DIR = Path(__file__).parent / "reports"

TYPE_TARGET = 0.85
URGENCY_TARGET = 0.75
CRITICAL_RECALL_TARGET = 1.0


@dataclass(frozen=True)
class TargetCheck:
    """One quality target measured on the holdout."""

    name: str
    value: float | None
    minimum: float

    @property
    def met(self) -> bool:
        # No value (no critical message in the holdout) cannot be checked, so it does not count as met.
        return self.value is not None and self.value >= self.minimum


async def run_cases(
    client: LLMClient,
    dataset: Sequence[LabelledMessage],
    *,
    today: date,
    pause: float = 0.0,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> list[CaseResult]:
    """Classify every message, one at a time, waiting ``pause`` seconds between calls so as not to trip the provider's rate limit."""
    results = []
    for index, message in enumerate(dataset):
        if index and pause > 0:
            await sleep(pause)
        results.append(CaseResult(message, await classify_message(client, message.text, today=today)))
    return results


def check_targets(holdout: Sequence[CaseResult]) -> list[TargetCheck]:
    """The three targets, measured only on the holdout."""
    return [
        TargetCheck("Exactitud de tipo", type_accuracy(holdout), TYPE_TARGET),
        TargetCheck("Exactitud de urgencia", urgency_accuracy(holdout), URGENCY_TARGET),
        TargetCheck("Recall de críticos", critical_recall(holdout).recall, CRITICAL_RECALL_TARGET),
    ]


def build_report(results: Sequence[CaseResult], *, input_price: float | None, output_price: float | None) -> str:
    """The report in Markdown. Failures are listed only for the dev messages: the holdout is not looked at."""
    holdout = [result for result in results if result.message.split == "holdout"]
    dev = [result for result in results if result.message.split == "dev"]
    models = sorted({result.outcome.model for result in results if result.outcome.model})
    lines = ["# Informe de clasificación", "", f"Modelo: {', '.join(models) or 'ninguno respondió'}. Mensajes: {len(results)} ({len(holdout)} de holdout).", ""]

    lines += ["## Exactitud", "", "| | Tipo | Urgencia |", "|---|---|---|"]
    for name, subset in (("Total", results), ("Dev", dev), ("Holdout", holdout)):
        lines.append(f"| {name} | {type_accuracy(subset):.0%} | {urgency_accuracy(subset):.0%} |")

    lines += ["", "## Objetivos (holdout)", ""]
    for target in check_targets(holdout):
        value = "sin datos" if target.value is None else f"{target.value:.0%}"
        lines.append(f"- {target.name}: {value} (mínimo {target.minimum:.0%}) → {'CUMPLIDO' if target.met else 'NO CUMPLIDO'}")

    lines += ["", "## Críticos", ""]
    for name, subset in (("Total", results), ("Holdout", holdout)):
        recall = critical_recall(subset)
        value = "sin críticos" if recall.recall is None else f"{recall.recall:.0%}"
        missed = ", ".join(recall.missed_ids) or "ninguno"
        lines.append(f"- {name}: recall {value}; no detectados: {missed}")

    lines += ["", "## Respaldo", "", f"{fallback_count(results)} casos cayeron en el resultado de respaldo (cuentan como fallo).", ""]

    lines += ["## Matriz de confusión de tipos (filas: esperado; columnas: devuelto)", "", *_matrix_lines(results), ""]

    lines += ["## Fallos en dev", ""]
    wrong = [result for result in dev if not (result.type_correct and result.urgency_correct)]
    lines += [_failure_line(result) for result in wrong] or ["Ninguno."]

    input_tokens, output_tokens = total_tokens(results)
    lines += ["", "## Coste y latencia", "", f"- Tokens (incluidos los de intentos fallidos): {input_tokens} de entrada, {output_tokens} de salida."]
    if input_price is not None and output_price is not None:
        lines.append(f"- Coste: {cost_usd(input_tokens, output_tokens, input_price=input_price, output_price=output_price):.4f} $")
    stats = latency_stats(results)
    if stats is not None:
        lines.append(f"- Latencia (solo llamadas que funcionaron): media {stats.mean_ms:.0f} ms, percentil 95 {stats.p95_ms:.0f} ms")
    return "\n".join(lines) + "\n"


def _matrix_lines(results: Sequence[CaseResult]) -> list[str]:
    counts = confusion_matrix(results)
    intents = [intent for intent in Intent if any(counts[(intent, other)] or counts[(other, intent)] for other in Intent)]
    lines = ["| esperado \\ devuelto | " + " | ".join(intent.value for intent in intents) + " |", "|---|" + "---|" * len(intents)]
    for expected in intents:
        cells = " | ".join(str(counts[(expected, returned)] or "") for returned in intents)
        lines.append(f"| {expected.value} | {cells} |")
    return lines


def _failure_line(result: CaseResult) -> str:
    expected, got = result.message, result.outcome.classification
    note = " (respaldo)" if not result.outcome.model_answered else ""
    return f"- {expected.id}: esperado {expected.intent.value}/{expected.urgency.value}, devuelto {got.intent.value}/{got.urgency.value}{note} — «{expected.text}»"


def _today() -> date:
    return datetime.now(ZoneInfo(WORKSHOP_ZONE_NAME)).date()


async def main(
    argv: Sequence[str],
    *,
    client: LLMClient | None = None,
    dataset: Sequence[LabelledMessage] | None = None,
    reports_dir: Path = REPORTS_DIR,
    today: date | None = None,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> int:
    """Run the measurement, print and save the report. Returns 1 if the holdout misses a target."""
    parser = argparse.ArgumentParser(prog="python -m evals.run")
    parser.add_argument("--input-price", type=float, help="dollars per million input tokens")
    parser.add_argument("--output-price", type=float, help="dollars per million output tokens")
    parser.add_argument("--pause", type=float, default=0.0, help="seconds to wait between messages (to respect the provider's rate limit)")
    args = parser.parse_args(argv)

    if client is None:
        client = _real_client()
    messages = dataset if dataset is not None else load_dataset(DATASET_PATH)
    results = await run_cases(client, messages, today=today or _today(), pause=args.pause, sleep=sleep)
    report = build_report(results, input_price=args.input_price, output_price=args.output_price)

    reports_dir.mkdir(parents=True, exist_ok=True)
    path = reports_dir / f"{datetime.now(UTC):%Y%m%dT%H%M%SZ}.md"
    path.write_text(report, encoding="utf-8")
    print(report)
    print(f"Informe guardado en {path}")

    holdout = [result for result in results if result.message.split == "holdout"]
    return 0 if all(target.met for target in check_targets(holdout)) else 1


def _real_client() -> LLMClient:
    """The Gemini client with retries. Imported here so that the tests never load the SDK."""
    from tallerbot.classifier.gemini import GeminiClient
    from tallerbot.classifier.retry import RetryingLLM
    from tallerbot.config import gemini_settings, load_settings

    return RetryingLLM(GeminiClient(gemini_settings(load_settings())))


if __name__ == "__main__":
    import sys

    sys.exit(asyncio.run(main(sys.argv[1:])))
