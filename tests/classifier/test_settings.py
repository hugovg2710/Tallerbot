"""Gemini settings: optional for the API, demanded by whoever uses the model."""

import pytest

from tallerbot.config import GEMINI_API_KEY, GEMINI_MODEL, Settings, gemini_settings, load_settings
from tallerbot.db.config import DATABASE_URL
from tallerbot.db.errors import ConfigurationError

KEY = "AIza-fake-secret-key"
DB = "postgresql+psycopg://user:pw@localhost:5432/tallerbot"


@pytest.fixture(autouse=True)
def database(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(DATABASE_URL, DB)
    monkeypatch.delenv(GEMINI_API_KEY, raising=False)
    monkeypatch.delenv(GEMINI_MODEL, raising=False)


def test_the_api_settings_load_without_gemini_variables() -> None:
    settings = load_settings()

    assert settings.gemini_api_key is None
    assert settings.gemini_model is None


def test_both_variables_are_read(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(GEMINI_API_KEY, KEY)
    monkeypatch.setenv(GEMINI_MODEL, "some-model")

    gemini = gemini_settings(load_settings())

    assert gemini.api_key.get_secret_value() == KEY
    assert gemini.model == "some-model"


@pytest.mark.parametrize(("key", "model", "missing"), [(None, "m", GEMINI_API_KEY), (KEY, None, GEMINI_MODEL), ("", "m", GEMINI_API_KEY), ("   ", "m", GEMINI_API_KEY), (KEY, "", GEMINI_MODEL)])
def test_a_missing_or_empty_variable_is_named_without_showing_values(monkeypatch: pytest.MonkeyPatch, key: str | None, model: str | None, missing: str) -> None:
    if key is not None:
        monkeypatch.setenv(GEMINI_API_KEY, key)
    if model is not None:
        monkeypatch.setenv(GEMINI_MODEL, model)

    with pytest.raises(ConfigurationError, match=missing) as caught:
        gemini_settings(load_settings())

    assert KEY not in str(caught.value)


def test_the_key_never_shows_in_printed_or_serialized_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(GEMINI_API_KEY, KEY)
    monkeypatch.setenv(GEMINI_MODEL, "some-model")
    settings = load_settings()
    gemini = gemini_settings(settings)

    outputs = [str(settings), repr(settings), str(settings.model_dump()), settings.model_dump_json(), repr(gemini), str(gemini)]

    for output in outputs:
        assert KEY not in output


def test_settings_accepts_the_fields_directly() -> None:
    assert Settings(database_url=DB, gemini_api_key=KEY).gemini_model is None
