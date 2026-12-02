"""The migrations, on their own database so a failure cannot break the other tests."""

from collections.abc import Iterator
from uuid import uuid4

import psycopg
import pytest
from database_support import ROOT, alembic, connect, with_database
from psycopg import sql

from tallerbot.db.config import DatabaseSettings

TABLES = {
    "mechanics",
    "working_hours",
    "workshop_closures",
    "agenda_blocks",
    "service_types",
    "customers",
    "vehicles",
    "appointments",
    "booking_offers",
    "messages",
    "inbound_events",
}

COLUMNS = """
    SELECT table_name, ordinal_position, column_name, data_type, is_nullable, column_default, identity_generation
    FROM information_schema.columns
    WHERE table_schema = 'public' AND table_name <> 'alembic_version'
"""

CONSTRAINTS = """
    SELECT conrelid::regclass::text, conname, pg_get_constraintdef(oid)
    FROM pg_constraint
    WHERE connamespace = 'public'::regnamespace AND conrelid <> 0 AND conrelid::regclass::text <> 'alembic_version'
"""


def rows(connection: psycopg.Connection, query: str) -> set[tuple]:
    return set(connection.execute(query).fetchall())


def app_tables(settings: DatabaseSettings) -> set[str]:
    with connect(settings) as connection:
        return {name for (name,) in rows(connection, "SELECT tablename FROM pg_tables WHERE schemaname = 'public'")} - {"alembic_version"}


@pytest.fixture
def reference_database(test_settings: DatabaseSettings) -> Iterator[DatabaseSettings]:
    """A temporary database built from sql/schema_draft.sql, always dropped at the end."""
    name = f"tallerbot_test_ref_{uuid4().hex[:12]}"
    settings = with_database(test_settings, name)
    with connect(test_settings) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        try:
            with connect(settings) as connection:
                connection.execute((ROOT / "sql" / "schema_draft.sql").read_text(encoding="utf-8"))
            yield settings
        finally:
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))


def test_upgrade_creates_the_tables_and_the_exclusion(empty_database) -> None:
    alembic(empty_database, "upgrade", "head")
    assert app_tables(empty_database) == TABLES
    with connect(empty_database) as connection:
        assert rows(connection, "SELECT conname FROM pg_constraint WHERE contype = 'x'") == {("appointments_no_overlap",)}
        assert len(rows(connection, "SELECT version_num FROM alembic_version")) == 1


def test_downgrade_removes_the_tables_and_can_be_redone(empty_database) -> None:
    alembic(empty_database, "upgrade", "head")
    alembic(empty_database, "downgrade", "base")
    assert app_tables(empty_database) == set()
    alembic(empty_database, "upgrade", "head")
    assert app_tables(empty_database) == TABLES


@pytest.mark.parametrize("query", [COLUMNS, CONSTRAINTS], ids=["columns", "constraints"])
def test_migrated_schema_is_equivalent_to_the_reference_sql(empty_database, reference_database, query) -> None:
    alembic(empty_database, "upgrade", "head")
    with connect(empty_database) as migrated, connect(reference_database) as reference:
        expected = rows(reference, query)
        assert expected, "the reference database is empty"
        assert rows(migrated, query) == expected
