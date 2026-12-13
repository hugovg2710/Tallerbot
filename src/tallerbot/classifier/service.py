"""Classify a customer message: ask the model and apply the rules that must not depend on it."""

import logging
from dataclasses import dataclass
from datetime import date, timedelta

from tallerbot.classifier.llm import LLMClient, LLMError, LLMInvalidOutput
from tallerbot.classifier.prompt import build_system_prompt, build_user_message
from tallerbot.domain.enums import Intent, Urgency
from tallerbot.domain.models import MessageClassification

logger = logging.getLogger(__name__)

MAX_DAYS_AHEAD = 60

# What the flow gets when the model gave no usable answer. It is not a real
# classification (see ``model_answered``) and holds no text from the customer.
_FALLBACK = MessageClassification(intent=Intent.OTHER, urgency=Urgency.LOW, summary="No se pudo clasificar el mensaje automáticamente.")


@dataclass(frozen=True)
class ClassificationOutcome:
    """A classification plus whether the model really produced it, and what it cost.

    ``model_answered`` is False for the fallback result: whoever uses it must not
    trust its urgency. ``model``, ``latency_ms`` and the tokens are those of the call.
    """

    classification: MessageClassification
    model_answered: bool
    model: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: float | None = None


async def classify_message(client: LLMClient, text: str, *, today: date) -> ClassificationOutcome:
    """Classify ``text``. ``today`` is the workshop's date (Europe/Madrid), given by the caller."""
    try:
        result = await client.generate(
            system=build_system_prompt(today),
            user=build_user_message(text),
            schema=MessageClassification,
        )
    except LLMError as error:
        # The type and reason of the error are logged, never the customer's text: the adapter writes its messages without it.
        logger.warning("classifier fallback: %s: %s", type(error).__name__, error)
        tokens = error if isinstance(error, LLMInvalidOutput) else None
        return ClassificationOutcome(
            classification=_FALLBACK,
            model_answered=False,
            input_tokens=tokens.input_tokens if tokens else 0,
            output_tokens=tokens.output_tokens if tokens else 0,
        )
    classification = _preferred_date_in_range(_service_only_when_booking(result.parsed), today)
    return ClassificationOutcome(
        classification=classification,
        model_answered=True,
        model=result.model,
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
        latency_ms=result.latency_ms,
    )


def _preferred_date_in_range(classification: MessageClassification, today: date) -> MessageClassification:
    """Drop a preferred date in the past or beyond 60 days; the time and the rest stay."""
    day = classification.preferred_date
    if day is None or today <= day <= today + timedelta(days=MAX_DAYS_AHEAD):
        return classification
    return classification.model_copy(update={"preferred_date": None})


def _service_only_when_booking(classification: MessageClassification) -> MessageClassification:
    """A symptom is not a service request: outside a booking the service is emptied, whatever the model said."""
    if classification.intent is Intent.BOOK_APPOINTMENT or classification.service_type is None:
        return classification
    return classification.model_copy(update={"service_type": None})
