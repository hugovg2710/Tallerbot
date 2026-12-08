"""Helpers of the integration tests: safety check, migrations and base data."""

import os
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import psycopg
from pydantic import SecretStr
from sqlalchemy import make_url
from sqlalchemy.dialects.postgresql import Range

from tallerbot.db.config import DATABASE_URL, DatabaseSettings
from tallerbot.db.models import Appointment

ROOT = Path(__file__).resolve().parents[2]
_TEST_DATABASE_NAME = re.compile(r"tallerbot_test(_[a-z0-9]+)*")


def require_test_database(settings: DatabaseSettings) -> DatabaseSettings:
    """Refuse anything but a local test database: the tests drop every table."""
    name = make_url(settings.url.get_secret_value()).database or ""
    if not settings.is_local or not _TEST_DATABASE_NAME.fullmatch(name):
        raise RuntimeError("los tests de integración solo se ejecutan contra una base local llamada tallerbot_test")
    return settings


def with_database(settings: DatabaseSettings, name: str) -> DatabaseSettings:
    """Same server and user, another test database."""
    url = make_url(settings.url.get_secret_value()).set(database=name)
    return require_test_database(DatabaseSettings(url=SecretStr(url.render_as_string(hide_password=False))))


def connect(settings: DatabaseSettings) -> psycopg.Connection:
    """Open a plain psycopg connection in autocommit mode."""
    url = make_url(settings.url.get_secret_value()).set(drivername="postgresql")
    return psycopg.connect(url.render_as_string(hide_password=False), autocommit=True)


def migrations_database(test_settings: DatabaseSettings) -> DatabaseSettings:
    """The second test database, created if missing: the only one where tests really commit."""
    settings = with_database(test_settings, "tallerbot_test_migrations")
    with connect(test_settings) as connection:
        if connection.execute("SELECT 1 FROM pg_database WHERE datname = 'tallerbot_test_migrations'").fetchone() is None:
            connection.execute("CREATE DATABASE tallerbot_test_migrations")
    return settings


def alembic(settings: DatabaseSettings, *args: str) -> None:
    """Run an Alembic command on a test database, in its own process (env.py starts an event loop)."""
    require_test_database(settings)
    env = os.environ | {DATABASE_URL: settings.url.get_secret_value()}
    result = subprocess.run([sys.executable, "-m", "alembic", *args], cwd=ROOT, env=env, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(f"alembic {' '.join(args)} ha fallado:\n{result.stderr}")


@dataclass(frozen=True)
class Workshop:
    """Ids of the base rows every agenda test needs."""

    mechanic_id: int
    other_mechanic_id: int
    customer_id: int
    other_customer_id: int

    def appointment(self, start: datetime, end: datetime, **changes) -> Appointment:
        """Build a confirmed appointment of the first mechanic and customer."""
        values = {
            "mechanic_id": self.mechanic_id,
            "customer_id": self.customer_id,
            "service_type": "brakes",
            "period": Range(start, end, bounds="[)"),
            "status": "confirmed",
            "urgency": "low",
        }
        return Appointment(**(values | changes))
