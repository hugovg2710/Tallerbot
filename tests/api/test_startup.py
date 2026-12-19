"""The API configuration: validated at startup and never showing secrets."""

import os
import subprocess
import sys
import traceback

import pytest
from pydantic import ValidationError

from tallerbot.config import TELEGRAM_BOT_TOKEN, TELEGRAM_WEBHOOK_SECRET, Settings, load_settings, telegram_token
from tallerbot.db.config import DATABASE_URL
from tallerbot.db.errors import ConfigurationError

PASSWORD = "s3cr3t-password"
VALID_URL = f"postgresql+psycopg://user:{PASSWORD}@localhost:5432/tallerbot"
INVALID_URL = f"mysql://user:{PASSWORD}@localhost:5432/tallerbot"
# Fake values that do not look like real ones, so secret scanners leave them alone.
BOT_TOKEN = "test-bot-token-not-real"
WEBHOOK_SECRET = "test_webhook_secret-not-real"


def test_valid_url_is_loaded(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(DATABASE_URL, VALID_URL)

    settings = load_settings()

    assert settings.database.url.get_secret_value() == VALID_URL


def test_missing_variable_is_named(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(DATABASE_URL, raising=False)

    with pytest.raises(ConfigurationError, match=DATABASE_URL):
        load_settings()


@pytest.mark.parametrize("url", [INVALID_URL, f"not a url {PASSWORD}", f"postgresql+psycopg://user:{PASSWORD}@localhost:port/tallerbot", ""])
def test_invalid_url_never_shows_in_the_traceback(monkeypatch: pytest.MonkeyPatch, url: str) -> None:
    monkeypatch.setenv(DATABASE_URL, url)

    with pytest.raises(ConfigurationError, match=DATABASE_URL) as caught:
        load_settings()

    output = "".join(traceback.format_exception(caught.value))
    assert PASSWORD not in output
    assert not url or url not in output


def test_direct_validation_error_hides_the_input(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(DATABASE_URL, INVALID_URL)

    with pytest.raises(ValidationError) as caught:
        Settings()

    assert PASSWORD not in str(caught.value)


def test_printed_or_serialized_settings_hide_the_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(DATABASE_URL, VALID_URL)
    settings = load_settings()

    outputs = [str(settings), repr(settings), str(settings.model_dump()), settings.model_dump_json(), str(settings.database)]

    for output in outputs:
        assert PASSWORD not in output
        assert VALID_URL not in output


@pytest.mark.parametrize("url", [INVALID_URL, None])
def test_the_api_process_refuses_to_start_without_showing_secrets(url: str | None) -> None:
    env = {name: value for name, value in os.environ.items() if name != DATABASE_URL}
    if url is not None:
        env[DATABASE_URL] = url

    # If the configuration were accepted the server would keep running and the timeout would fail the test.
    result = subprocess.run([sys.executable, "-m", "uvicorn", "tallerbot.api.app:app", "--port", "0"], env=env, capture_output=True, text=True, timeout=30, check=False)

    output = result.stdout + result.stderr
    assert result.returncode != 0
    assert DATABASE_URL in output
    assert PASSWORD not in output
    assert INVALID_URL not in output


@pytest.mark.parametrize("prefix", ["TALLERBOT_GEMINI_", "TALLERBOT_TELEGRAM_"])
def test_the_api_process_starts_without_the_optional_variables(prefix: str) -> None:
    env = {name: value for name, value in os.environ.items() if not name.startswith(prefix)}
    env[DATABASE_URL] = VALID_URL

    # The server keeps running when the configuration is accepted: the timeout is the success.
    with pytest.raises(subprocess.TimeoutExpired):
        subprocess.run([sys.executable, "-m", "uvicorn", "tallerbot.api.app:app", "--port", "0"], env=env, capture_output=True, text=True, timeout=5, check=False)


# --- Telegram -----------------------------------------------------------------


@pytest.fixture
def without_telegram(monkeypatch: pytest.MonkeyPatch) -> None:
    """A valid database URL and no Telegram variables, whatever the shell has."""
    monkeypatch.setenv(DATABASE_URL, VALID_URL)
    monkeypatch.delenv(TELEGRAM_BOT_TOKEN, raising=False)
    monkeypatch.delenv(TELEGRAM_WEBHOOK_SECRET, raising=False)


@pytest.mark.usefixtures("without_telegram")
def test_the_telegram_variables_are_optional() -> None:
    settings = load_settings()

    assert settings.telegram_bot_token is None
    assert settings.telegram_webhook_secret is None


@pytest.mark.usefixtures("without_telegram")
@pytest.mark.parametrize("token", [None, "", "   "])
def test_a_missing_or_empty_token_is_named(monkeypatch: pytest.MonkeyPatch, token: str | None) -> None:
    if token is not None:
        monkeypatch.setenv(TELEGRAM_BOT_TOKEN, token)

    with pytest.raises(ConfigurationError, match=TELEGRAM_BOT_TOKEN):
        telegram_token(load_settings())


@pytest.mark.usefixtures("without_telegram")
def test_both_telegram_variables_are_read(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(TELEGRAM_BOT_TOKEN, BOT_TOKEN)
    monkeypatch.setenv(TELEGRAM_WEBHOOK_SECRET, WEBHOOK_SECRET)

    settings = load_settings()

    assert telegram_token(settings).get_secret_value() == BOT_TOKEN
    assert settings.telegram_webhook_secret is not None
    assert settings.telegram_webhook_secret.get_secret_value() == WEBHOOK_SECRET


@pytest.mark.usefixtures("without_telegram")
def test_the_telegram_values_never_show_in_printed_or_serialized_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(TELEGRAM_BOT_TOKEN, BOT_TOKEN)
    monkeypatch.setenv(TELEGRAM_WEBHOOK_SECRET, WEBHOOK_SECRET)
    settings = load_settings()

    outputs = [str(settings), repr(settings), str(settings.model_dump()), settings.model_dump_json(), repr(telegram_token(settings))]

    for output in outputs:
        assert BOT_TOKEN not in output
        assert WEBHOOK_SECRET not in output


@pytest.mark.usefixtures("without_telegram")
@pytest.mark.parametrize("secret", ["con espacio", "ñandú", "a" * 257, "secret!"])
def test_a_webhook_secret_with_characters_telegram_rejects_is_named_without_its_value(monkeypatch: pytest.MonkeyPatch, secret: str) -> None:
    monkeypatch.setenv(TELEGRAM_WEBHOOK_SECRET, secret)

    with pytest.raises(ConfigurationError, match=TELEGRAM_WEBHOOK_SECRET) as caught:
        load_settings()

    output = "".join(traceback.format_exception(caught.value))
    assert secret not in output
    assert DATABASE_URL not in output


@pytest.mark.usefixtures("without_telegram")
@pytest.mark.parametrize("secret", ["a", "A" * 256, "abc_XYZ-019"])
def test_a_webhook_secret_telegram_accepts_is_loaded(monkeypatch: pytest.MonkeyPatch, secret: str) -> None:
    monkeypatch.setenv(TELEGRAM_WEBHOOK_SECRET, secret)

    settings = load_settings()

    assert settings.telegram_webhook_secret is not None
    assert settings.telegram_webhook_secret.get_secret_value() == secret
