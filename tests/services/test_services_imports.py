"""The core does not depend on the adapters: services/ never imports channels/ nor api/."""

import ast
from pathlib import Path

import tallerbot.services

SERVICES_DIR = Path(tallerbot.services.__file__).parent
FORBIDDEN = ("tallerbot.channels", "tallerbot.api")


def imported_modules(source: str) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            found.add(node.module)
    return found


def test_services_do_not_import_adapters() -> None:
    files = sorted(SERVICES_DIR.rglob("*.py"))
    assert files
    for path in files:
        bad = {module for module in imported_modules(path.read_text(encoding="utf-8")) if module.startswith(FORBIDDEN)}
        assert bad == set(), path.name


def test_the_detector_finds_an_adapter_import() -> None:
    assert imported_modules("from tallerbot.channels.telegram.client import TelegramClient") == {"tallerbot.channels.telegram.client"}
