"""The runner with a scripted FakeLLM: report, exit code and the guarantee that CI does not measure."""

from datetime import date
from pathlib import Path

import pytest
from fakes import FakeLLM

import evals.run
from evals.dataset import LabelledMessage
from evals.run import main
from tallerbot.classifier.llm import LLMUnavailable
from tallerbot.domain.enums import Intent, Urgency
from tallerbot.domain.models import MessageClassification

TODAY = date(2027, 1, 11)
CI_WORKFLOW = Path(__file__).parents[2] / ".github" / "workflows" / "ci.yml"


def message(id: str, intent: Intent, urgency: Urgency, split: str, category: str = "normal") -> LabelledMessage:
    return LabelledMessage.model_validate({"id": id, "text": f"texto {id}", "intent": intent, "urgency": urgency, "tags": [category], "split": split})


def reply(intent: Intent, urgency: Urgency = Urgency.LOW) -> MessageClassification:
    return MessageClassification(intent=intent, urgency=urgency, summary="resumen")


DATASET = [
    message("d1", Intent.BOOK_APPOINTMENT, Urgency.LOW, "dev"),
    message("d2", Intent.GREETING, Urgency.LOW, "dev"),
    message("h1", Intent.QUOTE_REQUEST, Urgency.LOW, "holdout"),
    message("h2", Intent.TECHNICAL_QUESTION, Urgency.CRITICAL, "holdout", "peligro"),
]
ALL_RIGHT = [reply(Intent.BOOK_APPOINTMENT), reply(Intent.GREETING), reply(Intent.QUOTE_REQUEST), reply(Intent.TECHNICAL_QUESTION, Urgency.CRITICAL)]


@pytest.fixture(autouse=True)
def never_the_real_model(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom() -> None:
        raise AssertionError("the tests must not create the real client")

    monkeypatch.setattr(evals.run, "_real_client", boom)


async def run(script: list, argv: list[str], tmp_path: Path) -> int:
    return await main(argv, client=FakeLLM(script), dataset=DATASET, reports_dir=tmp_path, today=TODAY)


async def test_a_perfect_model_meets_the_targets_and_the_report_is_saved(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = await run(list(ALL_RIGHT), [], tmp_path)

    assert code == 0
    assert "NO CUMPLIDO" not in capsys.readouterr().out
    assert len(list(tmp_path.glob("*.md"))) == 1


async def test_a_missed_critical_in_the_holdout_exits_non_zero_and_is_listed(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    script = [*ALL_RIGHT[:3], reply(Intent.TECHNICAL_QUESTION, Urgency.LOW)]

    code = await run(script, [], tmp_path)

    out = capsys.readouterr().out
    assert code == 1
    assert "Recall de críticos: 0% (mínimo 100%) → NO CUMPLIDO" in out
    assert "no detectados: h2" in out


async def test_a_type_accuracy_below_target_marks_it_and_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    script = [*ALL_RIGHT[:2], reply(Intent.OTHER), ALL_RIGHT[3]]

    code = await run(script, [], tmp_path)

    assert code == 1
    assert "Exactitud de tipo: 50% (mínimo 85%) → NO CUMPLIDO" in capsys.readouterr().out


async def test_the_fallback_counts_as_a_miss_and_is_reported(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    script = [LLMUnavailable("503"), *ALL_RIGHT[1:]]

    await run(script, [], tmp_path)

    out = capsys.readouterr().out
    assert "1 casos cayeron en el resultado de respaldo" in out
    assert "d1: esperado book_appointment/low, devuelto other/low (respaldo)" in out


async def test_dev_failures_are_listed_but_holdout_ones_are_not(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    script = [reply(Intent.OTHER), ALL_RIGHT[1], reply(Intent.OTHER), ALL_RIGHT[3]]

    await run(script, [], tmp_path)

    out = capsys.readouterr().out
    assert "- d1: esperado" in out
    assert "- h1: esperado" not in out


async def test_without_prices_the_report_shows_tokens_and_no_dollars(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    await run(list(ALL_RIGHT), [], tmp_path)

    out = capsys.readouterr().out
    assert "40 de entrada, 20 de salida" in out
    assert "$" not in out


async def test_with_both_prices_the_report_shows_the_cost(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    await run(list(ALL_RIGHT), ["--input-price", "1.0", "--output-price", "2.0"], tmp_path)

    assert "Coste: 0.0001 $" in capsys.readouterr().out


async def test_it_waits_between_messages_but_not_before_the_first_or_after_the_last(tmp_path: Path) -> None:
    waits: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        waits.append(seconds)

    await main(["--pause", "7"], client=FakeLLM(list(ALL_RIGHT)), dataset=DATASET, reports_dir=tmp_path, today=TODAY, sleep=fake_sleep)

    assert waits == [7.0, 7.0, 7.0]


async def test_without_pause_it_never_sleeps(tmp_path: Path) -> None:
    waits: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        waits.append(seconds)

    await main([], client=FakeLLM(list(ALL_RIGHT)), dataset=DATASET, reports_dir=tmp_path, today=TODAY, sleep=fake_sleep)

    assert waits == []


def test_ci_never_runs_the_evals() -> None:
    assert "evals" not in CI_WORKFLOW.read_text(encoding="utf-8")
