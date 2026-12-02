import pytest

from tallerbot.db.config import DATABASE_URL, load_database_settings
from tallerbot.db.errors import ConfigurationError

PASSWORD = "synthetic-pass"


def test_valid_url_is_loaded_and_hidden_when_printed(monkeypatch) -> None:
    url = f"postgresql+psycopg://user:{PASSWORD}@localhost:5432/tallerbot"
    monkeypatch.setenv(DATABASE_URL, url)
    settings = load_database_settings()
    assert settings.url.get_secret_value() == url
    assert PASSWORD not in repr(settings)


@pytest.mark.parametrize("value", [None, ""])
def test_missing_variable_is_named(monkeypatch, value) -> None:
    monkeypatch.delenv(DATABASE_URL, raising=False)
    if value is not None:
        monkeypatch.setenv(DATABASE_URL, value)
    with pytest.raises(ConfigurationError, match=DATABASE_URL):
        load_database_settings()


@pytest.mark.parametrize(
    "url",
    [
        f"mysql://user:{PASSWORD}@localhost/tallerbot",
        f"postgresql+psycopg://user:{PASSWORD}@localhost",
        f"postgresql+psycopg://user:{PASSWORD}@localhost:port/tallerbot",
        PASSWORD,
    ],
)
def test_invalid_url_is_named_but_never_shown(monkeypatch, url) -> None:
    monkeypatch.setenv(DATABASE_URL, url)
    with pytest.raises(ConfigurationError, match=DATABASE_URL) as error:
        load_database_settings()
    assert PASSWORD not in str(error.value)
    assert error.value.__context__ is None  # no chained error that could show the URL
