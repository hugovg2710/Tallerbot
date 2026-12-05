"""The API recovers on its own when the database comes back."""

from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import make_url
from tcp_proxy import TcpProxy

from tallerbot.api.app import create_app
from tallerbot.db.config import DATABASE_URL, DatabaseSettings


@pytest.fixture
async def proxy(test_settings: DatabaseSettings) -> AsyncIterator[TcpProxy]:
    url = make_url(test_settings.url.get_secret_value())
    tcp_proxy = TcpProxy(url.host, url.port or 5432)
    await tcp_proxy.start()
    yield tcp_proxy
    await tcp_proxy.stop()


@pytest.fixture
async def client(monkeypatch: pytest.MonkeyPatch, test_settings: DatabaseSettings, proxy: TcpProxy) -> AsyncIterator[AsyncClient]:
    """The started application, reaching the test database through the proxy."""
    url = make_url(test_settings.url.get_secret_value()).set(host="127.0.0.1", port=proxy.port)
    monkeypatch.setenv(DATABASE_URL, url.render_as_string(hide_password=False))
    app = create_app()
    async with app.router.lifespan_context(app), AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as api:
        yield api


async def test_database_goes_down_and_comes_back(client: AsyncClient, proxy: TcpProxy) -> None:
    assert (await client.get("/health")).status_code == 200

    await proxy.stop()
    assert (await client.get("/health")).status_code == 503

    await proxy.start()
    assert (await client.get("/health")).status_code == 200


async def test_database_restarts_between_two_requests(client: AsyncClient, proxy: TcpProxy) -> None:
    assert (await client.get("/health")).status_code == 200

    await proxy.stop()
    await proxy.start()

    # The pooled connection is dead and the API has not noticed yet: pool_pre_ping replaces it.
    assert (await client.get("/health")).status_code == 200
