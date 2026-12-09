"""Retries for temporary model failures. Independent of any provider SDK."""

import asyncio
import random
from collections.abc import Awaitable, Callable

from pydantic import BaseModel

from tallerbot.classifier.llm import RETRYABLE_ERRORS, LLMClient, LLMResult

MAX_ATTEMPTS = 2
BASE_DELAY_SECONDS = 0.5


async def with_retries[R](
    call: Callable[[], Awaitable[R]],
    *,
    attempts: int = MAX_ATTEMPTS,
    base_delay: float = BASE_DELAY_SECONDS,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    jitter: Callable[[], float] = random.random,
) -> R:
    """Run ``call`` and repeat it only for temporary errors, at most ``attempts`` times.

    Wait ``base * 2^(n-1)`` plus a random amount up to that same value between attempts.
    The sleep and the random source are parameters so tests neither wait nor depend on chance.
    """
    for attempt in range(1, attempts + 1):
        try:
            return await call()
        except RETRYABLE_ERRORS:
            if attempt == attempts:
                raise
            delay = base_delay * 2 ** (attempt - 1)
            await sleep(delay + jitter() * delay)
    raise AssertionError("unreachable: the last attempt returns or raises")  # pragma: no cover


class RetryingLLM:
    """Wraps any ``LLMClient`` so its temporary failures are retried."""

    def __init__(self, inner: LLMClient, *, sleep: Callable[[float], Awaitable[None]] = asyncio.sleep) -> None:
        self._inner = inner
        self._sleep = sleep

    async def generate[T: BaseModel](self, *, system: str, user: str, schema: type[T]) -> LLMResult[T]:
        """Same contract as ``LLMClient.generate``, with retries."""
        return await with_retries(lambda: self._inner.generate(system=system, user=user, schema=schema), sleep=self._sleep)
