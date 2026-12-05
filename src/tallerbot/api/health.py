"""GET /health: is the application able to reach its database?"""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from tallerbot.api.dependencies import SessionDep
from tallerbot.db.availability import classify_failure, original_message
from tallerbot.services.health import HEALTH_TIMEOUT_SECONDS, check_database

logger = logging.getLogger(__name__)

router = APIRouter()


def health_timeout() -> float:
    """Seconds /health waits for the database. A dependency so that tests can shorten it."""
    return HEALTH_TIMEOUT_SECONDS


@router.get("/health")
async def health(session: SessionDep, timeout_seconds: Annotated[float, Depends(health_timeout)]) -> dict[str, str]:
    """200 if the database answers; 503 with the category if it is not available.

    Any other error is not caught here and becomes a 500 without details.
    """
    try:
        await check_database(session, timeout_seconds)
    except Exception as error:
        failure = classify_failure(error)
        if failure is None:
            raise
        # The category and the driver's text (it may name the server and the user). Never the URL.
        logger.warning("health check failed: %s: %s", failure, original_message(error))
        raise HTTPException(status_code=503, detail=failure.value) from None
    return {"status": "ok"}
