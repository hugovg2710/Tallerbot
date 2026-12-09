"""Retries: only temporary errors, at most two attempts, no real waiting."""

import pytest
from fakes import FakeLLM
from pydantic import BaseModel

from tallerbot.classifier.llm import LLMError, LLMInvalidOutput, LLMRateLimited, LLMUnavailable
from tallerbot.classifier.retry import RetryingLLM, with_retries


class Answer(BaseModel):
    word: str


class Sleeps:
    """Records the waits instead of sleeping."""

    def __init__(self) -> None:
        self.waits: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.waits.append(seconds)


async def run(script: list[BaseModel | Exception]) -> tuple[FakeLLM, Sleeps]:
    fake, sleeps = FakeLLM(script), Sleeps()
    await RetryingLLM(fake, sleep=sleeps).generate(system="s", user="u", schema=Answer)
    return fake, sleeps


async def test_it_recovers_on_the_second_attempt_after_waiting() -> None:
    fake, sleeps = await run([LLMUnavailable("503"), Answer(word="ok")])

    assert len(fake.calls) == 2
    assert len(sleeps.waits) == 1
    assert sleeps.waits[0] > 0


async def test_it_gives_up_after_exactly_two_calls() -> None:
    fake, sleeps = FakeLLM([LLMRateLimited("1"), LLMRateLimited("2")]), Sleeps()

    with pytest.raises(LLMRateLimited):
        await RetryingLLM(fake, sleep=sleeps).generate(system="s", user="u", schema=Answer)

    assert len(fake.calls) == 2
    assert len(sleeps.waits) == 1


@pytest.mark.parametrize("error", [LLMInvalidOutput("bad"), LLMError("401")])
async def test_permanent_errors_are_not_retried(error: LLMError) -> None:
    fake, sleeps = FakeLLM([error, Answer(word="never")]), Sleeps()

    with pytest.raises(type(error)):
        await RetryingLLM(fake, sleep=sleeps).generate(system="s", user="u", schema=Answer)

    assert len(fake.calls) == 1
    assert sleeps.waits == []


async def test_the_wait_grows_exponentially_with_jitter() -> None:
    waits = Sleeps()
    attempts = iter([LLMUnavailable("a"), LLMUnavailable("b"), LLMUnavailable("c"), "ok"])

    async def call() -> str:
        item = next(attempts)
        if isinstance(item, Exception):
            raise item
        return item

    result = await with_retries(call, attempts=4, base_delay=1.0, sleep=waits, jitter=lambda: 0.5)

    assert result == "ok"
    assert waits.waits == [1.5, 3.0, 6.0]


async def test_the_result_keeps_the_latency_of_the_attempt_that_worked() -> None:
    fake = FakeLLM([LLMUnavailable("503"), Answer(word="ok")], latency_ms=42.0)

    result = await RetryingLLM(fake, sleep=Sleeps()).generate(system="s", user="u", schema=Answer)

    assert result.latency_ms == 42.0
