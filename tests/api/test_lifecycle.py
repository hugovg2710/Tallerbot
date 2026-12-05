"""One engine per application and one session per request. No database is needed."""

import asyncio
from collections.abc import AsyncIterator

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from tallerbot.api import app as app_module
from tallerbot.api.dependencies import SessionDep
from tallerbot.db.config import DATABASE_URL, DatabaseSettings


@pytest.fixture(autouse=True)
def database_url(monkeypatch: pytest.MonkeyPatch) -> None:
    """A valid URL. Nothing connects to it."""
    monkeypatch.setenv(DATABASE_URL, "postgresql+psycopg://user:password@127.0.0.1:1/tallerbot")


@pytest.fixture
def engines(monkeypatch: pytest.MonkeyPatch) -> list[AsyncEngine]:
    """The engines the application creates."""
    created: list[AsyncEngine] = []
    real = app_module.create_engine

    def spy(settings: DatabaseSettings) -> AsyncEngine:
        created.append(real(settings))
        return created[-1]

    monkeypatch.setattr(app_module, "create_engine", spy)
    return created


@pytest.fixture
def disposed(monkeypatch: pytest.MonkeyPatch) -> list[AsyncEngine]:
    """The engines that have been closed."""
    closed: list[AsyncEngine] = []
    real = AsyncEngine.dispose

    async def spy(self: AsyncEngine, close: bool = True) -> None:
        closed.append(self)
        await real(self, close)

    monkeypatch.setattr(AsyncEngine, "dispose", spy)
    return closed


@pytest.fixture
def closed_sessions(monkeypatch: pytest.MonkeyPatch) -> list[AsyncSession]:
    """The sessions that have been closed."""
    closed: list[AsyncSession] = []
    real = AsyncSession.close

    async def spy(self: AsyncSession) -> None:
        closed.append(self)
        await real(self)

    monkeypatch.setattr(AsyncSession, "close", spy)
    return closed


async def client_of(app: FastAPI) -> AsyncIterator[AsyncClient]:
    """A client for an application that is already started."""
    async with AsyncClient(transport=ASGITransport(app=app, raise_app_exceptions=False), base_url="http://test") as client:
        yield client


async def test_one_engine_for_every_request_and_closed_on_stop(engines: list[AsyncEngine], disposed: list[AsyncEngine]) -> None:
    app = app_module.create_app()
    used: list[AsyncEngine] = []

    @app.get("/probe")
    async def probe(session: SessionDep) -> None:
        used.append(session.bind)

    async with app.router.lifespan_context(app):
        async for client in client_of(app):
            for _ in range(3):
                assert (await client.get("/probe")).status_code == 200
        assert disposed == []

    assert len(engines) == 1
    assert used == engines * 3
    assert disposed == engines


async def test_simultaneous_requests_get_different_sessions(closed_sessions: list[AsyncSession]) -> None:
    app = app_module.create_app()
    sessions: list[AsyncSession] = []
    both_inside = asyncio.Barrier(2)

    @app.get("/probe")
    async def probe(session: SessionDep) -> None:
        sessions.append(session)
        async with asyncio.timeout(2):
            await both_inside.wait()

    async with app.router.lifespan_context(app):
        async for client in client_of(app):
            responses = await asyncio.gather(client.get("/probe"), client.get("/probe"))

    assert [response.status_code for response in responses] == [200, 200]
    assert sessions[0] is not sessions[1]
    assert set(closed_sessions) == set(sessions)


async def test_session_is_closed_after_an_error(closed_sessions: list[AsyncSession]) -> None:
    app = app_module.create_app()
    sessions: list[AsyncSession] = []

    @app.get("/probe")
    async def probe(session: SessionDep) -> None:
        sessions.append(session)
        raise RuntimeError("boom")

    async with app.router.lifespan_context(app):
        async for client in client_of(app):
            assert (await client.get("/probe")).status_code == 500

    assert closed_sessions == sessions
