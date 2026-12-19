"""POST /telegram/webhook: the entry of Telegram updates in production."""

import hmac
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import SecretStr, ValidationError

from tallerbot.channels.telegram.dispatch import dispatch
from tallerbot.channels.telegram.models import TgUpdate
from tallerbot.config import TELEGRAM_BOT_TOKEN
from tallerbot.services.inbound import EventNotRegisteredError, failure_report

logger = logging.getLogger(__name__)

SECRET_HEADER = "X-Telegram-Bot-Api-Secret-Token"

router = APIRouter()


def secret_matches(received: str | None, expected: SecretStr | None) -> bool:
    """Compare in constant time: ``==`` stops at the first different character, and the time it takes gives the secret away."""
    if received is None or expected is None:
        return False
    return hmac.compare_digest(received.encode(), expected.get_secret_value().encode())


async def require_secret(request: Request, secret: Annotated[str | None, Header(alias=SECRET_HEADER)] = None) -> None:
    """401 unless the header has the configured secret. Without a configured secret, always 401."""
    if not secret_matches(secret, request.app.state.telegram_webhook_secret):
        raise HTTPException(status_code=401, detail="no autorizado")


@router.post("/telegram/webhook", dependencies=[Depends(require_secret)])
async def telegram_webhook(request: Request) -> dict[str, bool]:
    """Process the update and answer 200, also if processing fails, so Telegram does not resend it.

    The body is read here, after the secret: a request without it gets 401 whatever it sends.
    503 if there is no bot token or the update could not be registered (Telegram retries).
    """
    gateway = request.app.state.telegram_gateway
    if gateway is None:
        logger.error("webhook sin token: falta la variable de entorno %s", TELEGRAM_BOT_TOKEN)
        raise HTTPException(status_code=503, detail="bot no configurado")
    try:
        update = TgUpdate.model_validate_json(await request.body())
    except ValidationError:
        # Without the details: they would echo the input back.
        raise HTTPException(status_code=422, detail="update no válido") from None
    try:
        await dispatch(update, sessions=request.app.state.session_factory, handler=request.app.state.telegram_handler, channel=gateway)
    except EventNotRegisteredError as error:
        logger.error("update %s sin registrar: %s", update.update_id, error)
        raise HTTPException(status_code=503, detail="no disponible") from None
    except Exception as error:
        logger.error("update %s fallido: %s", update.update_id, failure_report(error))
    return {"ok": True}
