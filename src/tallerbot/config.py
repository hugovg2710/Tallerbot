"""Application settings, validated when the API starts."""

import re
from dataclasses import dataclass

from pydantic import SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from tallerbot.db.config import DATABASE_URL, DatabaseSettings
from tallerbot.db.errors import ConfigurationError

GEMINI_API_KEY = "TALLERBOT_GEMINI_API_KEY"
GEMINI_MODEL = "TALLERBOT_GEMINI_MODEL"
TELEGRAM_BOT_TOKEN = "TALLERBOT_TELEGRAM_BOT_TOKEN"
TELEGRAM_WEBHOOK_SECRET = "TALLERBOT_TELEGRAM_WEBHOOK_SECRET"

# What setWebhook accepts as secret_token: checked here so a bad secret fails locally, not on deploy.
_WEBHOOK_SECRET = re.compile(r"[A-Za-z0-9_-]{1,256}")

# Why each field can be rejected. The message names the variable, never the value.
_INVALID = {
    "database_url": f"la variable de entorno {DATABASE_URL} falta o no es una URL postgresql+psycopg://usuario:contraseña@servidor:puerto/base",
    "telegram_webhook_secret": f"la variable de entorno {TELEGRAM_WEBHOOK_SECRET} debe tener de 1 a 256 caracteres entre A-Z, a-z, 0-9, _ y -",
}


class Settings(BaseSettings):
    """Settings read from TALLERBOT_* environment variables. It does not read .env."""

    # hide_input_in_errors: by default Pydantic prints the rejected value, password included.
    model_config = SettingsConfigDict(env_prefix="TALLERBOT_", frozen=True, hide_input_in_errors=True)

    database_url: SecretStr
    # Optional so the API starts without them; whoever uses them asks for them (gemini_settings, telegram_token).
    gemini_api_key: SecretStr | None = None
    gemini_model: str | None = None
    telegram_bot_token: SecretStr | None = None
    telegram_webhook_secret: SecretStr | None = None

    @field_validator("gemini_api_key", "gemini_model", "telegram_bot_token", "telegram_webhook_secret", mode="before")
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

    @field_validator("telegram_webhook_secret")
    @classmethod
    def _check_webhook_secret(cls, value: SecretStr | None) -> SecretStr | None:
        """Only the characters Telegram accepts in the secret header."""
        if value is not None and not _WEBHOOK_SECRET.fullmatch(value.get_secret_value()):
            raise ValueError("caracteres o longitud no admitidos")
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


def telegram_token(settings: Settings) -> SecretStr:
    """The bot token, or an error naming the missing variable (never a value)."""
    if settings.telegram_bot_token is None:
        raise ConfigurationError(f"falta la variable de entorno {TELEGRAM_BOT_TOKEN}")
    return settings.telegram_bot_token


def load_settings() -> Settings:
    """Read and validate the settings; the error names the variable but never shows its value."""
    try:
        return Settings()
    except ValidationError as error:
        # Only the field names are read from the error, never the rejected input.
        fields = [str(detail["loc"][0]) for detail in error.errors(include_input=False) if detail["loc"]]
        reasons = [_INVALID[field] for field in dict.fromkeys(fields) if field in _INVALID] or [_INVALID["database_url"]]
    # Raised outside the except block so the original error is not chained to this one.
    raise ConfigurationError(f"configuración no válida: {'; '.join(reasons)}")
