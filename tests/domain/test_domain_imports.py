"""The domain must not depend on infrastructure: only stdlib, Pydantic and itself."""

import ast
import sys
from pathlib import Path

import tallerbot.domain

DOMAIN_DIR = Path(tallerbot.domain.__file__).parent
ALLOWED_THIRD_PARTY = {"pydantic"}


def disallowed_imports(source: str) -> set[str]:
    """Return the imported modules that are neither stdlib, Pydantic nor tallerbot.domain."""
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level > 0:  # relative import: stays inside the domain package
                continue
            modules = [node.module or ""]
        else:
            continue
        for module in modules:
            top = module.split(".")[0]
            is_domain = module == "tallerbot.domain" or module.startswith("tallerbot.domain.")
            if top not in sys.stdlib_module_names and top not in ALLOWED_THIRD_PARTY and not is_domain:
                found.add(module)
    return found


def test_domain_files_only_import_allowed_modules() -> None:
    files = sorted(DOMAIN_DIR.rglob("*.py"))
    assert files, "no domain files found"
    for path in files:
        assert disallowed_imports(path.read_text(encoding="utf-8")) == set(), str(path.relative_to(DOMAIN_DIR))


def test_detector_flags_infrastructure_imports() -> None:
    assert disallowed_imports("import sqlalchemy") == {"sqlalchemy"}
    assert disallowed_imports("from fastapi import FastAPI") == {"fastapi"}
    assert disallowed_imports("import tallerbot.services") == {"tallerbot.services"}


def test_detector_accepts_allowed_imports() -> None:
    source = "import enum\nfrom datetime import date\nimport pydantic\nfrom tallerbot.domain.enums import Urgency\nfrom .enums import Intent\n"
    assert disallowed_imports(source) == set()
