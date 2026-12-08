"""The engine must be pure: only stdlib, Pydantic, the domain and itself, and no clock."""

import ast
import sys
from pathlib import Path

import tallerbot.scheduling

SCHEDULING_DIR = Path(tallerbot.scheduling.__file__).parent
ALLOWED_THIRD_PARTY = {"pydantic"}
ALLOWED_OWN_PACKAGES = ("tallerbot.domain", "tallerbot.scheduling")
# Methods that read the current date or time: datetime.now(), date.today(), datetime.utcnow()...
CLOCK_CALLS = {"now", "today", "utcnow"}


def _is_own_allowed(module: str) -> bool:
    return any(module == package or module.startswith(f"{package}.") for package in ALLOWED_OWN_PACKAGES)


def disallowed_imports(source: str) -> set[str]:
    """Return the imported modules that are neither stdlib, Pydantic, the domain nor the engine."""
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level == 1:  # "from .x": stays inside scheduling, which has no subpackages
                continue
            if node.level > 1:  # "from ..x": leaves the package
                found.add("." * node.level + (node.module or ""))
                continue
            modules = [node.module or ""]
        else:
            continue
        for module in modules:
            top = module.split(".")[0]
            if top not in sys.stdlib_module_names and top not in ALLOWED_THIRD_PARTY and not _is_own_allowed(module):
                found.add(module)
    return found


def clock_reads(source: str) -> set[str]:
    """Return the ways the source reads the clock.

    The whole ``time`` module is rejected: everything it offers that the engine could
    use reads the clock (time.time(), time.monotonic()...). ``datetime.time`` is the
    wall-clock hour type and is fine.
    """
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import) and any(alias.name == "time" for alias in node.names):
            found.add("import time")
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module == "time":
            found.add("from time import ...")
        elif isinstance(node, ast.Call):
            func = node.func
            name = func.attr if isinstance(func, ast.Attribute) else func.id if isinstance(func, ast.Name) else None
            if name in CLOCK_CALLS:
                found.add(f"{name}()")
    return found


def engine_files() -> list[Path]:
    files = sorted(SCHEDULING_DIR.rglob("*.py"))
    assert files, "no scheduling files found"
    return files


def test_scheduling_files_only_import_allowed_modules() -> None:
    for path in engine_files():
        assert disallowed_imports(path.read_text(encoding="utf-8")) == set(), str(path.relative_to(SCHEDULING_DIR))


def test_scheduling_files_do_not_read_the_clock() -> None:
    for path in engine_files():
        assert clock_reads(path.read_text(encoding="utf-8")) == set(), str(path.relative_to(SCHEDULING_DIR))


def test_import_detector_flags_infrastructure() -> None:
    assert disallowed_imports("import sqlalchemy") == {"sqlalchemy"}
    assert disallowed_imports("from tallerbot.repositories.local_time import WORKSHOP_ZONE") == {"tallerbot.repositories.local_time"}
    assert disallowed_imports("import tallerbot.db") == {"tallerbot.db"}
    assert disallowed_imports("from ..repositories import agenda") == {"..repositories"}
    assert disallowed_imports("from .. import db") == {".."}


def test_import_detector_accepts_allowed_modules() -> None:
    source = "from datetime import time\nfrom zoneinfo import ZoneInfo\nimport pydantic\nfrom tallerbot.domain.models import TimeSlot\nfrom tallerbot.scheduling.availability import subtract\nfrom .availability import free_slots\n"
    assert disallowed_imports(source) == set()


def test_clock_detector_flags_clock_reads() -> None:
    assert clock_reads("from datetime import datetime\nx = datetime.now()") == {"now()"}
    assert clock_reads("import datetime\nx = datetime.date.today()") == {"today()"}
    assert clock_reads("from datetime import datetime\nx = datetime.utcnow()") == {"utcnow()"}
    assert clock_reads("import time\nx = time.time()") == {"import time"}
    assert clock_reads("from time import monotonic\nx = monotonic()") == {"from time import ..."}


def test_clock_detector_accepts_wall_clock_hours() -> None:
    assert clock_reads("from datetime import datetime, time\nx = datetime.combine(d, time(9), tzinfo=tz)") == set()
