"""The common path of an update (dispatch and process_event), against PostgreSQL."""

import logging

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from telegram_support import FakeChannel, load_update

from tallerbot.channels.telegram.dispatch import dispatch
from tallerbot.db.models import InboundEvent
from tallerbot.services.channel import ChannelGateway, Event
from tallerbot.services.echo import echo

Sessions = async_sessionmaker[AsyncSession]


async def status_of(sessions: Sessions, update_id: int) -> tuple[str, str | None]:
    async with sessions() as session:
        row = await session.scalar(select(InboundEvent).where(InboundEvent.event_id == str(update_id)))
    assert row is not None
    return row.status, row.error


async def failing(event: Event, channel: ChannelGateway) -> None:
    raise ValueError("la matrícula 1234ABC no cuadra")


async def test_an_update_is_processed_and_left_as_done(committed_sessions: Sessions) -> None:
    channel = FakeChannel()
    update = load_update("private_text")

    assert await dispatch(update, sessions=committed_sessions, handler=echo, channel=channel) is True

    assert [action[0] for action in channel.actions] == ["send"]
    assert await status_of(committed_sessions, update.update_id) == ("done", None)


async def test_a_repeated_update_after_a_restart_is_not_processed_again(committed_sessions: Sessions) -> None:
    channel = FakeChannel()
    update = load_update("private_text")

    await dispatch(update, sessions=committed_sessions, handler=echo, channel=channel)
    # A new process (a restarted poller) gets the same update again.
    assert await dispatch(update, sessions=committed_sessions, handler=echo, channel=FakeChannel()) is False

    assert len(channel.actions) == 1


async def test_an_ignored_update_is_left_as_done(committed_sessions: Sessions) -> None:
    channel = FakeChannel()
    update = load_update("group_text")

    await dispatch(update, sessions=committed_sessions, handler=echo, channel=channel)

    assert channel.actions == []
    assert await status_of(committed_sessions, update.update_id) == ("done", None)


async def test_a_failing_handler_leaves_the_event_failed_and_logs_without_the_text(committed_sessions: Sessions, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    update = load_update("private_text")

    assert await dispatch(update, sessions=committed_sessions, handler=failing, channel=FakeChannel()) is True

    assert await status_of(committed_sessions, update.update_id) == ("failed", "ValueError")
    assert f"evento telegram {update.update_id} fallido" in caplog.text
    assert "ValueError" in caplog.text
    assert "test_inbound_dispatch.py" in caplog.text
    assert "1234ABC" not in caplog.text
