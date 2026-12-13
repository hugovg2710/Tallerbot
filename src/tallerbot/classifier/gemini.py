"""The Gemini adapter: the only module that imports the Google SDK."""

import logging
import time
from typing import Any

import httpx
from google import genai
from google.genai import errors, types
from pydantic import BaseModel, ValidationError

from tallerbot.classifier.llm import LLMError, LLMInvalidOutput, LLMRateLimited, LLMResult, LLMUnavailable, total_output_tokens
from tallerbot.config import GeminiSettings

logger = logging.getLogger(__name__)

TIMEOUT_MS = 10_000  # per attempt; Gemini rejects any deadline under 10 s with a 400
TEMPERATURE = 0.0


def http_options(timeout_ms: int = TIMEOUT_MS) -> types.HttpOptions:
    """A timeout per attempt and no SDK retries: ours are the only ones, and they know what is temporary."""
    return types.HttpOptions(timeout=timeout_ms, retry_options=types.HttpRetryOptions(attempts=1))


def build_sdk_client(settings: GeminiSettings) -> genai.Client:
    """The real SDK client, configured for this project."""
    return genai.Client(api_key=settings.api_key.get_secret_value(), http_options=http_options())


def translate_error(error: Exception) -> LLMError:
    """Turn an SDK or network failure into one of our errors. The provider's message is not copied."""
    if isinstance(error, errors.APIError):
        code = error.code
        if code == 429:
            return LLMRateLimited("límite de peticiones (429)")
        if isinstance(code, int) and code >= 500:
            return LLMUnavailable(f"proveedor no disponible ({code})")
        return LLMError(f"el proveedor rechazó la petición ({code})")
    if isinstance(error, httpx.TimeoutException | TimeoutError):
        return LLMUnavailable("tiempo de espera agotado")
    if isinstance(error, httpx.TransportError):
        return LLMUnavailable("fallo de red")
    return LLMError(f"fallo inesperado del proveedor ({type(error).__name__})")


class GeminiClient:
    """Fulfils ``LLMClient`` with Gemini: JSON output, temperature 0 and always validated."""

    def __init__(self, settings: GeminiSettings, *, sdk_client: Any = None, thinking_budget: int | None = None) -> None:
        self._model = settings.model
        self._sdk = sdk_client if sdk_client is not None else build_sdk_client(settings)
        self._thinking_budget = thinking_budget

    def __repr__(self) -> str:
        return f"GeminiClient(model={self._model!r})"

    async def generate[T: BaseModel](self, *, system: str, user: str, schema: type[T]) -> LLMResult[T]:
        """One attempt: ask, measure, validate. Retries are the caller's business."""
        # With no budget nothing is sent and the model keeps its own reasoning default.
        thinking = types.ThinkingConfig(thinking_budget=self._thinking_budget) if self._thinking_budget is not None else None
        config = types.GenerateContentConfig(system_instruction=system, temperature=TEMPERATURE, response_mime_type="application/json", response_schema=schema, thinking_config=thinking)
        started = time.perf_counter()
        try:
            response = await self._sdk.aio.models.generate_content(model=self._model, contents=user, config=config)
        except Exception as error:
            translated = translate_error(error)
            self._log(0, 0, started, type(translated).__name__)
            raise translated from error

        latency_ms = (time.perf_counter() - started) * 1000
        usage = response.usage_metadata
        input_tokens = (usage.prompt_token_count if usage else 0) or 0
        output_tokens = total_output_tokens(usage.candidates_token_count if usage else None, usage.thoughts_token_count if usage else None)
        try:
            parsed = self._validate(response, schema)
        except LLMInvalidOutput as invalid:
            self._log(input_tokens, output_tokens, started, "LLMInvalidOutput")
            raise LLMInvalidOutput(str(invalid), input_tokens=input_tokens, output_tokens=output_tokens) from None
        self._log(input_tokens, output_tokens, started, "ok")
        return LLMResult(parsed=parsed, model=self._model, input_tokens=input_tokens, output_tokens=output_tokens, latency_ms=latency_ms)

    @staticmethod
    def _validate[T: BaseModel](response: Any, schema: type[T]) -> T:
        """Never trust the forced schema: empty, blocked, truncated or wrong output is invalid."""
        candidates = response.candidates or []
        if not candidates:
            raise LLMInvalidOutput("respuesta sin candidatos (bloqueada o vacía)")
        finish = candidates[0].finish_reason
        if finish is not None and finish != types.FinishReason.STOP:
            raise LLMInvalidOutput(f"la respuesta terminó con {finish.name}")
        text = response.text
        if not text or not text.strip():
            raise LLMInvalidOutput("respuesta vacía")
        try:
            return schema.model_validate_json(text)
        except ValidationError as error:
            # Only the field and the kind of failure go into the error, never the value: it may echo what the customer wrote.
            problems = ", ".join(f"{'.'.join(str(part) for part in problem['loc']) or 'respuesta'} ({problem['type']})" for problem in error.errors())
            raise LLMInvalidOutput(f"la respuesta no cumple el esquema: {problems}") from None

    def _log(self, input_tokens: int, output_tokens: int, started: float, outcome: str) -> None:
        """One line per call with measures and result, never the content."""
        latency_ms = (time.perf_counter() - started) * 1000
        logger.info("llm_call model=%s input_tokens=%d output_tokens=%d latency_ms=%.0f outcome=%s", self._model, input_tokens, output_tokens, latency_ms, outcome)
