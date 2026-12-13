"""Try the model by hand: type a message, see the classification, the tokens and the latency.

Run: uv run --env-file .env python scripts/try_classifier.py ["message"]
Without an argument it asks for messages until an empty line. Use synthetic text only.
"""

import asyncio
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

from tallerbot.classifier.gemini import GeminiClient
from tallerbot.classifier.llm import LLMError, LLMInvalidOutput
from tallerbot.classifier.prompt import WORKSHOP_ZONE_NAME, build_system_prompt, build_user_message
from tallerbot.classifier.retry import RetryingLLM
from tallerbot.config import gemini_settings, load_settings
from tallerbot.domain.models import MessageClassification


async def classify(client: RetryingLLM, text: str) -> None:
    """Classify one message and print the result and what it cost."""
    try:
        today = datetime.now(ZoneInfo(WORKSHOP_ZONE_NAME)).date()
        result = await client.generate(system=build_system_prompt(today), user=build_user_message(text), schema=MessageClassification)
    except LLMInvalidOutput as error:
        print(f"  salida inválida: {error} (tokens: {error.input_tokens} entrada, {error.output_tokens} salida)")
    except LLMError as error:
        # The adapter hides the provider's message; here, with synthetic text, show it to diagnose.
        print(f"  error del modelo ({type(error).__name__}): {error}")
        if error.__cause__ is not None:
            print(f"  causa original: {error.__cause__!r}")
    else:
        print(f"  {result.parsed.model_dump_json(exclude_none=True)}")
        print(f"  modelo={result.model} tokens: {result.input_tokens} entrada, {result.output_tokens} salida; latencia: {result.latency_ms:.0f} ms")


async def main(messages: list[str]) -> None:
    """Read the messages (arguments or terminal) and classify each one."""
    client = RetryingLLM(GeminiClient(gemini_settings(load_settings())))
    if messages:
        for text in messages:
            await classify(client, text)
        return
    while text := input("mensaje> ").strip():
        await classify(client, text)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
