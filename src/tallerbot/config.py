"""Application settings, validated when the API starts."""

from pydantic import SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from tallerbot.db.config import DATABASE_URL, DatabaseSettings
from tallerbot.db.errors import ConfigurationError


class Settings(BaseSettings):
    """Settings read from TALLERBOT_* environment variables. It does not read .env."""

    # hide_input_in_errors: by default Pydantic prints the rejected value, password included.
    model_config = SettingsConfigDict(env_prefix="TALLERBOT_", frozen=True, hide_input_in_errors=True)

    database_url: SecretStr

    @field_validator("database_url")
    @classmethod
    def _check_database_url(cls, value: SecretStr) -> SecretStr:
        """Apply the same rules as the rest of the database layer."""
        DatabaseSettings(url=value)
        return value

    @property
    def database(self) -> DatabaseSettings:
        """The settings the database layer expects."""
        return DatabaseSettings(url=self.database_url)


def load_settings() -> Settings:
    """Read and validate the settings; the error names the variable but never shows its value."""
    try:
        return Settings()
    except ValidationError:
        pass
    # Raised outside the except block so the original error is not chained to this one.
    raise ConfigurationError(f"configuración no válida: la variable de entorno {DATABASE_URL} falta o no es una URL postgresql+psycopg://usuario:contraseña@servidor:puerto/base")
