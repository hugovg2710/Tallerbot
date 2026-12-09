"""Application settings, validated when the API starts."""

from dataclasses import dataclass

from pydantic import SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from tallerbot.db.config import DATABASE_URL, DatabaseSettings
from tallerbot.db.errors import ConfigurationError

GEMINI_API_KEY = "TALLERBOT_GEMINI_API_KEY"
GEMINI_MODEL = "TALLERBOT_GEMINI_MODEL"


class Settings(BaseSettings):
    """Settings read from TALLERBOT_* environment variables. It does not read .env."""

    # hide_input_in_errors: by default Pydantic prints the rejected value, password included.
    model_config = SettingsConfigDict(env_prefix="TALLERBOT_", frozen=True, hide_input_in_errors=True)

    database_url: SecretStr
    # Optional so the API starts without them; whoever uses the model asks for them with gemini_settings().
    gemini_api_key: SecretStr | None = None
    gemini_model: str | None = None

    @field_validator("gemini_api_key", "gemini_model", mode="before")
    @classmethod
    def _blank_is_absent(cls, value: object) -> object:
        """An empty variable counts as not set."""
        if isinstance(value, str) and not value.strip():
            return None
        return value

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


@dataclass(frozen=True)
class GeminiSettings:
    """What the Gemini adapter needs. The key never shows in repr or logs."""

    api_key: SecretStr
    model: str


def gemini_settings(settings: Settings) -> GeminiSettings:
    """The Gemini settings, or an error naming the missing variable (never a value)."""
    if settings.gemini_api_key is None:
        raise ConfigurationError(f"falta la variable de entorno {GEMINI_API_KEY}")
    if settings.gemini_model is None:
        raise ConfigurationError(f"falta la variable de entorno {GEMINI_MODEL}")
    return GeminiSettings(api_key=settings.gemini_api_key, model=settings.gemini_model)


def load_settings() -> Settings:
    """Read and validate the settings; the error names the variable but never shows its value."""
    try:
        return Settings()
    except ValidationError:
        pass
    # Raised outside the except block so the original error is not chained to this one.
    raise ConfigurationError(f"configuración no válida: la variable de entorno {DATABASE_URL} falta o no es una URL postgresql+psycopg://usuario:contraseña@servidor:puerto/base")
