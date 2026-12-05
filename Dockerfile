# Imagen provisional: la de producción se tratará con el despliegue.
FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_PYTHON_DOWNLOADS=never

# Primero las dependencias: esta capa solo se rehace si cambian.
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --locked --no-dev --no-install-project

COPY src/ src/
RUN uv sync --locked --no-dev --no-editable

CMD ["/app/.venv/bin/uvicorn", "tallerbot.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
