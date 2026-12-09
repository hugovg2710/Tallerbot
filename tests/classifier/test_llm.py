"""The LLM contract: the measurable result and the fake that fulfils it."""

import pytest
from fakes import FakeLLM
from pydantic import BaseModel

from tallerbot.classifier.llm import LLMClient, LLMInvalidOutput, LLMRateLimited, LLMResult, total_output_tokens


class Answer(BaseModel):
    word: str


async def ask(client: LLMClient) -> LLMResult[Answer]:
    """Takes anything that fulfils the interface, as the real code will."""
    return await client.generate(system="s", user="u", schema=Answer)


async def test_a_valid_answer_carries_the_schema_and_the_measures() -> None:
    result = await ask(FakeLLM([Answer(word="hola")], model="m", input_tokens=15, output_tokens=13))

    assert result.parsed == Answer(word="hola")
    assert (result.model, result.input_tokens, result.output_tokens) == ("m", 15, 13)
    assert result.latency_ms >= 0


def test_reasoning_tokens_are_billed_as_output() -> None:
    assert total_output_tokens(14, 1381) == 1395


def test_without_reasoning_data_only_the_answer_counts() -> None:
    assert total_output_tokens(13, None) == 13


def test_missing_token_data_counts_as_zero() -> None:
    assert total_output_tokens(None, None) == 0


def test_invalid_output_carries_the_tokens_it_consumed() -> None:
    error = LLMInvalidOutput("bad", input_tokens=15, output_tokens=13)

    assert (error.input_tokens, error.output_tokens) == (15, 13)


async def test_the_fake_raises_scripted_errors_and_records_calls() -> None:
    fake = FakeLLM([LLMRateLimited("x"), Answer(word="ok")])

    with pytest.raises(LLMRateLimited):
        await ask(fake)
    result = await ask(fake)

    assert result.parsed.word == "ok"
    assert len(fake.calls) == 2
