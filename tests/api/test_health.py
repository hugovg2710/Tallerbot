"""GET /health without a database: the session is replaced or points to a fake server."""

import asyncio
import logging
import socket
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import psycopg
import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import exc

from tallerbot.api.app import create_app
from tallerbot.api.dependencies import get_session
from tallerbot.api.health import health_timeout
from tallerbot.db.availability import original_message
from tallerbot.db.config import DATABASE_URL
from tallerbot.services.health import HEALTH_TIMEOUT_SECONDS


class FailingSession:
    """A session whose queries raise the given error."""

    def __init__(self, error: BaseException) -> None:
        self.error = error

    async def execute(self, *_: object) -> None:
        raise self.error


def operational(message: str) -> exc.OperationalError:
    return exc.OperationalError("SELECT 1", {}, psycopg.OperationalError(message))


@asynccontextmanager
async def client_of(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app=app, raise_app_exceptions=False), base_url="http://test") as client:
        yield client


def app_failing_with(error: BaseException) -> FastAPI:
    app = create_app()
    app.dependency_overrides[get_session] = lambda: FailingSession(error)
    return app


@pytest.mark.parametrize(
    ("error", "category"),
    [
        (operational('connection to server at "10.0.0.5", port 5432 failed: Connection refused'), "database unreachable"),
        (operational("failed to resolve host 'db': [Errno -2] Name or service not known"), "database unreachable"),
        (operational('connection failed: FATAL:  password authentication failed for user "tallerbot"'), "authentication failed"),
        (operational('connection failed: FATAL:  database "tallerbto" does not exist'), "database not found"),
        (operational("connection timeout expired"), "database timeout"),
        (exc.TimeoutError("QueuePool limit reached"), "database timeout"),
        (operational("FATAL:  sorry, too many clients already"), "database unavailable"),
        (exc.InterfaceError("SELECT 1", {}, psycopg.InterfaceError("the connection is closed")), "database unavailable"),
    ],
)
async def test_unavailable_database_answers_503_with_the_category_only(error: BaseException, category: str, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING):
        async with client_of(app_failing_with(error)) as client:
            response = await client.get("/health")

    assert response.status_code == 503
    assert response.json() == {"detail": category}
    assert category in caplog.text
    assert original_message(error) in caplog.text


@pytest.mark.parametrize(
    "error",
    [
        exc.ProgrammingError("SELEC 1", {}, psycopg.ProgrammingError('syntax error at or near "SELEC"')),
        exc.InvalidRequestError("the session is misused: secret detail"),
        RuntimeError("a bug with a secret detail"),
        FileNotFoundError("/secret/path"),
    ],
)
async def test_our_own_errors_answer_500_without_details(error: BaseException) -> None:
    async with client_of(app_failing_with(error)) as client:
        response = await client.get("/health")

    assert response.status_code == 500
    assert response.text == "Internal Server Error"


def test_the_default_timeout_is_five_seconds() -> None:
    assert HEALTH_TIMEOUT_SECONDS == 5
    assert health_timeout() == 5


async def test_a_server_that_never_answers_gives_503_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    # The kernel accepts the connections of a listening socket; nobody ever replies.
    with socket.create_server(("127.0.0.1", 0)) as silent:
        monkeypatch.setenv(DATABASE_URL, f"postgresql+psycopg://user:password@127.0.0.1:{silent.getsockname()[1]}/tallerbot")
        app = create_app()
        app.dependency_overrides[health_timeout] = lambda: 0.5
        loop = asyncio.get_running_loop()
        async with app.router.lifespan_context(app), client_of(app) as client:
            started = loop.time()
            async with asyncio.timeout(20):
                response = await client.get("/health")
            elapsed = loop.time() - started

    assert response.status_code == 503
    assert response.json() == {"detail": "database timeout"}
    assert 0.4 <= elapsed < 3
