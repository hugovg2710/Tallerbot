"""Check what is inside the API image.

Reads from standard input the paths of the application folder, without the virtual environment:

    docker run --rm IMAGE find /app -path /app/.venv -prune -o -print | python3 infra/check_image.py
"""

import sys
from fnmatch import fnmatch
from pathlib import PurePosixPath

APP = PurePosixPath("/app")
ALLOWED = {"pyproject.toml", "uv.lock", "README.md", "src"}
REQUIRED = {"pyproject.toml", "src"}
SENSITIVE = (".env*", "credentials*.json", "client_secret*.json", "token*.json")


def problems(paths: list[str]) -> list[str]:
    """What is wrong with the content; an empty list if nothing is."""
    found: list[str] = []
    top_level: set[str] = set()
    for line in paths:
        path = PurePosixPath(line.strip())
        if not line.strip() or path == APP:
            continue
        if not path.is_relative_to(APP):
            found.append(f"ruta inesperada: {path}")
            continue
        top_level.add(path.relative_to(APP).parts[0])
        if any(fnmatch(path.name, pattern) for pattern in SENSITIVE):
            found.append(f"fichero sensible: {path}")
    found += [f"no está en la lista de permitidos: {APP / name}" for name in sorted(top_level - ALLOWED)]
    # An empty or truncated listing must not pass as a clean image.
    found += [f"falta: {APP / name}" for name in sorted(REQUIRED - top_level)]
    return found


def main() -> int:
    """Print the problems; 1 if there is any."""
    found = problems(sys.stdin.read().splitlines())
    for problem in found:
        print(problem)
    if not found:
        print("contenido de la imagen correcto")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
