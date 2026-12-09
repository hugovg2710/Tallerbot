"""Only the Gemini adapter may import the Google SDK."""

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src"
ADAPTER = SRC / "tallerbot" / "classifier" / "gemini.py"


def imports_google_sdk(source: str) -> bool:
    """True if the code imports ``google.genai`` (or ``google``) in any form."""
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import) and any(alias.name == "google" or alias.name.startswith("google.") for alias in node.names):
            return True
        if isinstance(node, ast.ImportFrom) and node.module and (node.module == "google" or node.module.startswith("google.")):
            return True
    return False


def test_only_the_gemini_adapter_imports_the_sdk() -> None:
    importers = {path for path in SRC.rglob("*.py") if imports_google_sdk(path.read_text(encoding="utf-8"))}

    assert importers == {ADAPTER}


def test_the_check_detects_every_import_form() -> None:
    for code in ("import google.genai", "from google import genai", "from google.genai import types", "import google.genai as g"):
        assert imports_google_sdk(code), code
    assert not imports_google_sdk("import logging\nfrom tallerbot.config import Settings")
