"""Health of the application."""

import asyncio

from sqlalchemy.ext.asyncio import AsyncSession

from tallerbot.repositories.health import ping

HEALTH_TIMEOUT_SECONDS = 5.0


async def check_database(session: AsyncSession, timeout_seconds: float = HEALTH_TIMEOUT_SECONDS) -> None:
    """Return if the database answers in time; otherwise raise (TimeoutError if it does not answer)."""
    async with asyncio.timeout(timeout_seconds):
        await ping(session)
