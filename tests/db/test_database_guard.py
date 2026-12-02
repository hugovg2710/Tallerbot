import pytest
from database_support import require_test_database
from pydantic import SecretStr

from tallerbot.db.config import DatabaseSettings


def settings(location: str) -> DatabaseSettings:
    return DatabaseSettings(url=SecretStr(f"postgresql+psycopg://user:synthetic-pass@{location}"))


@pytest.mark.parametrize("location", ["localhost:5432/tallerbot_test", "127.0.0.1/tallerbot_test_migrations"])
def test_local_test_database_is_accepted(location) -> None:
    assert require_test_database(settings(location)) == settings(location)


@pytest.mark.parametrize(
    "location",
    [
        "localhost:5432/tallerbot",
        "localhost:5432/other_tallerbot_test",
        "db.example.com/tallerbot_test",
        "localhost/tallerbot_test?host=db.example.com",
        "localhost/tallerbot_test?dbname=tallerbot",
    ],
)
def test_any_other_database_is_rejected_without_showing_the_url(location) -> None:
    with pytest.raises(RuntimeError) as error:
        require_test_database(settings(location))
    assert "synthetic-pass" not in str(error.value)
