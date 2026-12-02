"""Alembic environment: how to connect and which tables should exist."""

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import Connection

from tallerbot.db.config import load_database_settings
from tallerbot.db.models import Base
from tallerbot.db.session import create_engine

if context.config.config_file_name is not None:
    fileConfig(context.config.config_file_name, disable_existing_loggers=False)


def run_migrations(connection: Connection) -> None:
    """Run the pending migrations inside a transaction."""
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_online() -> None:
    """Connect to the database in TALLERBOT_DATABASE_URL and migrate it."""
    engine = create_engine(load_database_settings())
    try:
        async with engine.connect() as connection:
            await connection.run_sync(run_migrations)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    raise NotImplementedError("el modo offline (--sql) no está configurado")

asyncio.run(run_online())
