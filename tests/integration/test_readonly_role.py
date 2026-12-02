"""The real script of the read-only role, run with a role of the tests (roles belong to the whole server)."""

from collections.abc import Iterator
from datetime import date
from uuid import uuid4

import psycopg
import pytest
from database_support import ROOT, alembic, connect
from psycopg import sql
from pydantic import SecretStr
from sqlalchemy import make_url

from data.synthetic.seed import run
from tallerbot.db.config import DatabaseSettings

ROLE = "tallerbot_ro_test"
SCRIPT = ROOT / "infra" / "initdb" / "02-readonly-role.sql"


def drop_role(connection: psycopg.Connection) -> None:
    if connection.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (ROLE,)).fetchone():
        connection.execute(sql.SQL("DROP OWNED BY {}").format(sql.Identifier(ROLE)))
        connection.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(ROLE)))


@pytest.fixture
def readonly_settings(empty_database: DatabaseSettings) -> Iterator[DatabaseSettings]:
    """Run the script on the migrated database and return the settings of the new role."""
    alembic(empty_database, "upgrade", "head")
    url = make_url(empty_database.url.get_secret_value())
    password = uuid4().hex
    with connect(empty_database) as admin:
        drop_role(admin)  # left over from an interrupted run
        script = SCRIPT.read_text(encoding="utf-8")
        for variable, value in {
            ':"ro_role"': sql.Identifier(ROLE),
            ':"ro_database"': sql.Identifier(url.database),
            ":'ro_password'": sql.Literal(password),
        }.items():
            script = script.replace(variable, value.as_string(admin))
        try:
            admin.execute(script)
            yield DatabaseSettings(url=SecretStr(url.set(username=ROLE, password=password).render_as_string(hide_password=False)))
        finally:
            drop_role(admin)


async def test_role_reads_but_cannot_write(empty_database, readonly_settings) -> None:
    await run(empty_database, date(2026, 12, 3))
    with connect(readonly_settings) as connection:
        before = connection.execute("SELECT count(*) FROM appointments").fetchone()
        assert before[0] > 0
        for statement in (
            "DELETE FROM appointments WHERE status = 'cancelled'",
            "UPDATE appointments SET status = 'cancelled'",
            "INSERT INTO workshop_closures (day) VALUES ('2026-12-31')",
        ):
            with pytest.raises(psycopg.errors.InsufficientPrivilege) as error:
                connection.execute(statement)
            assert error.value.sqlstate == "42501"
        assert connection.execute("SELECT count(*) FROM appointments").fetchone() == before


def test_role_still_reads_after_migrating_again(empty_database, readonly_settings) -> None:
    alembic(empty_database, "downgrade", "base")
    alembic(empty_database, "upgrade", "head")
    with connect(readonly_settings) as connection:
        assert connection.execute("SELECT count(*) FROM appointments").fetchone() == (0,)
