"""The script that checks the content of the API image."""

import pytest

from infra.check_image import problems

CLEAN = ["/app", "/app/pyproject.toml", "/app/uv.lock", "/app/README.md", "/app/src", "/app/src/tallerbot/config.py"]


def test_only_allowed_files_pass() -> None:
    assert problems(CLEAN) == []


@pytest.mark.parametrize("path", ["/app/docs", "/app/.env", "/app/credentials.json", "/app/src/tallerbot/token.json", "/app/src/.env.local", "/app/src/client_secret_1.json"])
def test_anything_else_fails(path: str) -> None:
    assert any(path in problem for problem in problems([*CLEAN, path]))


def test_an_empty_listing_fails() -> None:
    assert problems([])
