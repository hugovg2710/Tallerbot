"""Queries about inbound events: the deduplication of what channels deliver."""

from sqlalchemy import func, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from tallerbot.db.models import InboundEvent
from tallerbot.domain.enums import Channel

RECEIVED = "received"
DONE = "done"
FAILED = "failed"


class InboundEventRepository:
    """Registers inbound events and saves how they ended."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def register(self, channel: Channel, event_id: str) -> bool:
        """Register the event; True if it is new, False if it was already there.

        One statement: of two registrations at the same time, the primary key lets
        only one insert, and the other gets no row back instead of an error.
        """
        statement = insert(InboundEvent).values(channel=channel.value, event_id=event_id, status=RECEIVED).on_conflict_do_nothing(index_elements=["channel", "event_id"]).returning(InboundEvent.event_id)
        return await self._session.scalar(statement) is not None

    async def mark(self, channel: Channel, event_id: str, error: BaseException | None = None) -> None:
        """Mark the event as done, or as failed with the type of the error.

        Only the type is saved: the text of an error may copy customer data or a secret.
        """
        values = {"status": DONE, "error": None} if error is None else {"status": FAILED, "error": type(error).__name__}
        await self._session.execute(update(InboundEvent).where(InboundEvent.channel == channel.value, InboundEvent.event_id == event_id).values(processed_at=func.now(), **values))
