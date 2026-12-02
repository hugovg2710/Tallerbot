# Desarrollo local con la base de datos

Lee esta guía para preparar PostgreSQL en local, cambiar el esquema, cargar datos sintéticos, ejecutar los tests de integración o conectar Claude a la base. Los comandos se ejecutan desde la raíz del repositorio. En WSL sin la integración de Docker Desktop, usa `docker.exe` en lugar de `docker`.

## Preparar el entorno

1. Copia `.env.example` a `.env` y rellena las dos URL. Una contraseña con `@`, `:`, `/` o `#` tiene que ir codificada (`@` es `%40`). El código no lee `.env`: lo carga `uv run --env-file .env`.

2. Crea el contenedor, si no lo tienes, con la misma contraseña que pusiste en `.env`:

   ```bash
   docker run -d --name tb-pg -p 127.0.0.1:5432:5432 -e POSTGRES_USER=tallerbot -e POSTGRES_PASSWORD=CONTRASEÑA -e POSTGRES_DB=tallerbot postgres:16
   ```

   Si ya existe y está parado: `docker start tb-pg`.

3. Crea las bases de pruebas, una sola vez:

   ```bash
   docker exec -i tb-pg psql -U tallerbot -d postgres -v ON_ERROR_STOP=1 < infra/initdb/01-databases.sql
   ```

## Migraciones

```bash
uv run --env-file .env alembic upgrade head
```

Para cambiar el esquema, edita `src/tallerbot/db/models.py` y genera un borrador:

```bash
uv run --env-file .env alembic revision --autogenerate -m "descripción"
```

El borrador se lee línea a línea antes de aplicarlo. Alembic no crea extensiones y escribe `%%` donde un `CHECK` lleva `%`; hay que corregirlo a mano. `test_migrations.py` exige que la base migrada y los modelos sean equivalentes a `sql/schema_draft.sql`, así que un cambio de esquema se hace en los tres sitios: modelos, migración y SQL. Al cambiar el SQL, ejecuta también `sql/checks.sql` (el comando está en su cabecera): no está en el CI.

`alembic downgrade base` borra todas las tablas con sus datos.

## Datos sintéticos

```bash
uv run --env-file .env python data/synthetic/seed.py
```

Crea el taller ficticio y unas 30 citas en los 14 días siguientes a hoy, o a `--reference-date AAAA-MM-DD`. Se puede repetir: sustituye las citas y los bloqueos marcados con `seed:` y no toca los demás. **Restablece el horario semanal del mecánico**, así que se pierden los tramos editados a mano. Solo funciona contra un servidor local. El proxy de Cloud SQL también parece local: no la ejecutes con él abierto.

Los festivos salen de la librería `holidays` (Castilla y León) y de los dos locales de León, que están escritos en el código y pueden cambiar cada año. Los datos de la librería están contrastados con fuentes oficiales solo hasta 2026 (versión 0.110).

## Tests

```bash
uv run --env-file .env pytest
```

Los tests de `tests/integration/` necesitan PostgreSQL y fallan si no está; nunca se omiten. Borran y recrean las tablas de `tallerbot_test` y `tallerbot_test_migrations`, y se niegan a ejecutarse contra cualquier base que no sea local y de pruebas. Los de dominio no necesitan base: `uv run pytest tests/domain`.

Cada test trabaja en una transacción que se deshace al final, aunque el código haga `commit()`. Si un test necesita confirmar de verdad, usa la fixture `empty_database`.

## Claude y la base de datos (MCP)

`.mcp.json` arranca MCP Toolbox con el rol `tallerbot_ro`, que solo puede leer. La garantía es ese rol: PostgreSQL rechaza cualquier escritura con el error `42501`. Se usa solo con la base local de datos sintéticos, nunca con Cloud SQL.

Crea el rol una sola vez, después de aplicar las migraciones. La contraseña se genera al azar y se guarda en `.env.mcp`, que git ignora:

```bash
RO_PW=$(openssl rand -hex 16)
(umask 077; printf 'POSTGRES_PASSWORD=%s\n' "$RO_PW" > .env.mcp)
docker exec -i tb-pg psql -U tallerbot -d tallerbot -v ON_ERROR_STOP=1 -v ro_role=tallerbot_ro -v ro_database=tallerbot -v ro_password="$RO_PW" < infra/initdb/02-readonly-role.sql
unset RO_PW
```

Reinicia Claude Code, aprueba el servidor `tallerbot-db` y compruébalo con `/mcp`. Necesita Node, porque se ejecuta con `npx`.
