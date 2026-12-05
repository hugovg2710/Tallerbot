"""The cheapest query that proves the database answers."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def ping(session: AsyncSession) -> None:
    """Run SELECT 1. It reads no table, so it works on a database without migrations."""
    await session.execute(text("SELECT 1"))
