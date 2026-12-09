"""Test doubles that never touch the network."""

from dataclasses import dataclass, field

from pydantic import BaseModel

from tallerbot.classifier.llm import LLMResult


@dataclass(frozen=True)
class Call:
    """One call received by the fake."""

    system: str
    user: str
    schema: type[BaseModel]


@dataclass
class FakeLLM:
    """Plays a script: each call returns the next item, or raises it if it is an exception.

    It fulfils ``LLMClient`` without inheriting from it.
    """

    script: list[BaseModel | Exception]
    model: str = "fake-model"
    input_tokens: int = 10
    output_tokens: int = 5
    latency_ms: float = 1.0
    calls: list[Call] = field(default_factory=list)

    async def generate[T: BaseModel](self, *, system: str, user: str, schema: type[T]) -> LLMResult[T]:
        self.calls.append(Call(system, user, schema))
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        assert isinstance(item, schema)
        return LLMResult(parsed=item, model=self.model, input_tokens=self.input_tokens, output_tokens=self.output_tokens, latency_ms=self.latency_ms)
