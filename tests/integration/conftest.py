"""Fixtures against a real PostgreSQL. Without it the tests fail: they are never skipped."""

from collections.abc import AsyncIterator

import pytest
from database_support import Workshop, alembic, connect, migrations_database, require_test_database
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from tallerbot.db.config import TEST_DATABASE_URL, DatabaseSettings, load_database_settings
from tallerbot.db.models import Customer, Mechanic, ServiceTypeRow
from tallerbot.db.session import create_engine, create_session_factory


@pytest.fixture(scope="session")
def test_settings() -> DatabaseSettings:
    """Settings of the test database, once checked that it is one."""
    return require_test_database(load_database_settings(TEST_DATABASE_URL))


@pytest.fixture(scope="session")
def migrated_settings(test_settings: DatabaseSettings) -> DatabaseSettings:
    """Rebuild the test database from its migrations, once per run."""
    alembic(test_settings, "downgrade", "base")
    alembic(test_settings, "upgrade", "head")
    return test_settings


@pytest.fixture
def empty_database(test_settings: DatabaseSettings) -> DatabaseSettings:
    """The migrations database, created if missing and without application tables.

    For tests that migrate or really commit: they cannot share the other database.
    """
    settings = migrations_database(test_settings)
    alembic(settings, "downgrade", "base")
    return settings


@pytest.fixture(scope="module")
def committed_settings(test_settings: DatabaseSettings) -> DatabaseSettings:
    """The migrations database, migrated once per module, for tests that really commit."""
    settings = migrations_database(test_settings)
    alembic(settings, "downgrade", "base")
    alembic(settings, "upgrade", "head")
    return settings


@pytest.fixture
async def committed_sessions(committed_settings: DatabaseSettings) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    """A session factory on the committed database, with inbound_events empty."""
    with connect(committed_settings) as connection:
        connection.execute("TRUNCATE inbound_events")
    engine = create_engine(committed_settings)
    yield create_session_factory(engine)
    await engine.dispose()


@pytest.fixture
async def session(migrated_settings: DatabaseSettings) -> AsyncIterator[AsyncSession]:
    """Session inside an outer transaction that is always rolled back.

    create_savepoint: a commit() in the tested code only closes a savepoint, so
    nothing outlives the test.
    """
    engine = create_async_engine(migrated_settings.url.get_secret_value(), poolclass=NullPool)
    async with engine.connect() as connection:
        transaction = await connection.begin()
        async with AsyncSession(bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False) as test_session:
            yield test_session
        await transaction.rollback()
    await engine.dispose()


@pytest.fixture
async def workshop(session: AsyncSession) -> Workshop:
    """Two mechanics, two customers and a service.

    It commits on purpose: if a test left data behind, the next one would fail
    here with a duplicated Telegram chat.
    """
    mechanics = [Mechanic(name=f"Mecánico {n}", telegram_chat_id=f"mech-{n}") for n in (1, 2)]
    customers = [Customer(name=f"Cliente {n}", telegram_chat_id=f"cust-{n}") for n in (1, 2)]
    session.add_all([*mechanics, *customers, ServiceTypeRow(code="brakes", name="Frenos", duration_minutes=90)])
    await session.commit()
    return Workshop(mechanics[0].id, mechanics[1].id, customers[0].id, customers[1].id)
