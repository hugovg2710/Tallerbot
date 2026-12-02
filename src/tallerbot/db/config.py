"""Database connection settings, read from environment variables."""

import os

from pydantic import BaseModel, ConfigDict, SecretStr, ValidationError, field_validator
from sqlalchemy import make_url
from sqlalchemy.exc import ArgumentError

from tallerbot.db.errors import ConfigurationError

DATABASE_URL = "TALLERBOT_DATABASE_URL"
TEST_DATABASE_URL = "TALLERBOT_TEST_DATABASE_URL"

_DRIVER = "postgresql+psycopg"
_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


class DatabaseSettings(BaseModel):
    """A validated database URL. SecretStr hides it when the object is printed."""

    model_config = ConfigDict(frozen=True)

    url: SecretStr

    @field_validator("url")
    @classmethod
    def _check_url(cls, value: SecretStr) -> SecretStr:
        """Require the psycopg driver, a host and a database name."""
        try:
            url = make_url(value.get_secret_value())
        except ArgumentError:
            raise ValueError("not a URL") from None
        if url.drivername != _DRIVER or not url.host or not url.database:
            raise ValueError("incomplete URL or unsupported driver")
        return value

    @property
    def is_local(self) -> bool:
        """True if the server is this machine. Query options are refused: ?host= would override the server."""
        url = make_url(self.url.get_secret_value())
        return url.host in _LOCAL_HOSTS and not url.query


def load_database_settings(variable: str = DATABASE_URL) -> DatabaseSettings:
    """Read and validate the URL in ``variable``; the error names it but never shows its value."""
    raw = os.environ.get(variable)
    if not raw:
        raise ConfigurationError(f"falta la variable de entorno {variable}")
    try:
        return DatabaseSettings(url=SecretStr(raw))
    except ValidationError:
        pass
    # Raised outside the except block so the original error, which could show the URL, is not chained.
    raise ConfigurationError(f"la variable de entorno {variable} no es una URL válida: se espera {_DRIVER}://usuario:contraseña@servidor:puerto/base")
