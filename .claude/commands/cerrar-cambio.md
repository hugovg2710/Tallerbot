---
description: Comprueba un cambio de OpenSpec antes de archivarlo
argument-hint: <nombre-del-cambio>
---
Para el cambio openspec/changes/$ARGUMENTS/:
1. Ejecuta uv run ruff check ., uv run ruff format --check . y uv run --env-file .env pytest.
   Si algo falla, para y enséñame el error: no lo arregles.
2. Ejecuta openspec validate $ARGUMENTS.
3. Lanza el subagente spec-reviewer sobre este cambio.
4. Lista las tareas de tasks.md sin marcar y los TODO que queden en el código.
5. Resume el resultado en una tabla: comprobación, estado, detalle.
No escribas mi entrada del diario ni archives el cambio: eso lo hago yo.
