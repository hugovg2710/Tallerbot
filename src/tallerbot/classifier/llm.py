"""The provider-independent contract for calling a language model.

Nothing here imports a provider SDK: only the adapter of each provider does.
"""

from dataclasses import dataclass
from typing import Protocol

from pydantic import BaseModel


class LLMError(Exception):
    """Any failure when calling the model. Not retryable unless a subclass says so."""


class LLMRateLimited(LLMError):
    """The provider asked us to slow down (HTTP 429). Temporary: retryable."""


class LLMUnavailable(LLMError):
    """Server failure (5xx) or timeout. Temporary: retryable."""


class LLMInvalidOutput(LLMError):
    """The answer was empty, blocked, truncated or did not match the schema.

    The provider bills the tokens even so, so they travel with the error.
    """

    def __init__(self, message: str, *, input_tokens: int = 0, output_tokens: int = 0) -> None:
        super().__init__(message)
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens


RETRYABLE_ERRORS: tuple[type[LLMError], ...] = (LLMRateLimited, LLMUnavailable)


@dataclass(frozen=True)
class LLMResult[T: BaseModel]:
    """A validated answer plus what it cost to get it.

    ``output_tokens`` includes the model's internal reasoning, which is billed as output.
    ``latency_ms`` is that of the attempt that worked, without waits between attempts.
    """

    parsed: T
    model: str
    input_tokens: int
    output_tokens: int
    latency_ms: float


class LLMClient(Protocol):
    """What the rest of the code needs from a model, whoever provides it."""

    async def generate[T: BaseModel](self, *, system: str, user: str, schema: type[T]) -> LLMResult[T]:
        """Answer ``user`` following ``system`` with an instance of ``schema``, or raise an ``LLMError``."""
        ...


def total_output_tokens(answer_tokens: int | None, reasoning_tokens: int | None) -> int:
    """Billed output: the answer plus the reasoning; a missing figure counts as 0."""
    return (answer_tokens or 0) + (reasoning_tokens or 0)
