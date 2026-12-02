# Proposal

## Why

El esquema de PostgreSQL existe solo como SQL de referencia (`sql/schema_draft.sql`, sesión 2): el programa Python todavía no puede usarlo. Para que los servicios de las sesiones siguientes (huecos, reservas, Telegram) lean y escriban la agenda, hace falta llevarlo al proyecto: modelos tipados, migraciones versionadas que lo creen en una base vacía, repositorios asíncronos donde viva el SQL y datos sintéticos con los que probar. Las garantías (sin solapes, idempotencia) solo se prueban de verdad contra PostgreSQL, así que también se añaden tests de integración.

## What Changes

- Modelos ORM de SQLAlchemy 2 (`src/tallerbot/db/`) para las 11 tablas, equivalentes al SQL de referencia: mismos tipos (`text`, `timestamptz`, `tstzrange`), mismos `CHECK`, exclusión y claves con los mismos nombres. Sin `relationship()` por ahora.
- Configuración de Alembic asíncrona y migración inicial revisada línea a línea contra el SQL de referencia, con `btree_gist` como primera sentencia de `upgrade()`. Un test de equivalencia compara la base migrada con la que crea `sql/schema_draft.sql`.
- Configuración de la conexión desde variables de entorno, con errores claros que nunca muestran el valor de la URL.
- Dos modelos de dominio nuevos e inmutables (`src/tallerbot/domain/`): el periodo ocupado, con su tipo (cita o bloqueo), y la cita próxima de un cliente.
- Repositorios asíncronos (`src/tallerbot/repositories/`) con `busy_periods(mechanic_id, start, end)` y `upcoming_for_customer(customer_id, now)`, que devuelven esos modelos e implementan en SQLAlchemy las consultas ya especificadas en la capacidad `database`.
- Semilla de datos sintéticos (`data/synthetic/seed.py`) para un taller de León: repetible, sin duplicados, con el calendario de festivos de Castilla y León y de León para cualquier año, y con casos fijos de cambio de hora. Solo se ejecuta contra bases locales.
- Tests de integración (`tests/integration/`) contra una base `tallerbot_test`, cada test en una transacción que se deshace; sin PostgreSQL fallan, no se omiten. Los tests de migración usan una base propia. PostgreSQL como servicio en el CI.
- Entorno local mínimo: PostgreSQL 16 en Docker, rol de solo lectura `tallerbot_ro` (`infra/initdb/02-readonly-role.sql`, con la contraseña fuera del fichero) y `.mcp.json` con un servidor MCP de PostgreSQL de solo lectura. `.env.example` con los nombres de las variables.
- Documentación: guía de desarrollo con el arranque de la base, las migraciones y los tests de integración.

Fuera de alcance: rutas, servicios y lógica de reservas; `docker-compose.yml` completo y la API (sesión 4); motor de disponibilidad (sesión 5); la consulta `todays_appointments`, que sigue siendo solo SQL de referencia hasta que un servicio la necesite; las pruebas de concurrencia con dos conexiones reales (sesión 6, reserva atómica); y apuntar el MCP a otra base que no sea la local con datos sintéticos.

## Capabilities

### New Capabilities

- `persistence`: acceso de la aplicación a la base de datos: migraciones reproducibles y reversibles, configuración segura de la conexión, repositorios asíncronos, semilla sintética repetible y tests de integración contra PostgreSQL real.

### Modified Capabilities

- `domain`: se añaden requisitos para los dos modelos nuevos (periodo ocupado y cita próxima). No cambia ningún requisito existente.

La capacidad `database` no cambia: define el esquema y sus garantías. `persistence` exige que la base creada por las migraciones las cumpla y que los repositorios devuelvan lo mismo que las consultas de referencia que `database` ya describe.

## Requisitos y su comprobación

Todos son deterministas y se cubren con tests; ninguno necesita `evals/`.

| Requisito | Test |
| --- | --- |
| `persistence`: Esquema creado por migraciones | `tests/integration/test_migrations.py` (base propia) |
| `persistence`: Garantías del esquema en la base migrada | `tests/integration/test_migrations.py` (equivalencia de la migración y de los modelos con `sql/schema_draft.sql`) y `tests/integration/test_constraints.py` (solapes) |
| `persistence`: Configuración de la conexión | `tests/db/test_config.py` |
| `persistence`: Periodos ocupados desde la aplicación | `tests/integration/test_repositories.py` |
| `persistence`: Próximas citas de un cliente desde la aplicación | `tests/integration/test_repositories.py` |
| `persistence`: Horas sin zona en los repositorios | `tests/integration/test_repositories.py` |
| `persistence`: Semilla de datos sintéticos | `tests/integration/test_seed.py` |
| `persistence`: Semilla repetible y regenerable | `tests/integration/test_seed.py` |
| `persistence`: Cierres del taller para cualquier año | `tests/integration/test_seed.py` |
| `persistence`: Casos de cambio de hora en la semilla | `tests/integration/test_seed.py` |
| `persistence`: Semilla solo en bases locales | `tests/integration/test_seed.py` |
| `persistence`: Tests solo en bases de pruebas | `tests/db/test_database_guard.py` |
| `persistence`: Acceso de solo lectura para desarrollo | `tests/integration/test_readonly_role.py` |
| `domain`: Periodo ocupado | `tests/domain/test_agenda_models.py` |
| `domain`: Cita próxima | `tests/domain/test_agenda_models.py` |
| `domain`: Periodo ocupado y cita próxima inmutables | `tests/domain/test_agenda_models.py` |

Se comprueban una vez a mano, sin requisito ni test propio, porque vigilan herramientas de desarrollo y no el producto: que los tests de integración fallen sin PostgreSQL y la configuración de `.mcp.json`.

## Impact

- Código nuevo: `src/tallerbot/db/`, `src/tallerbot/repositories/`, dos modelos en `src/tallerbot/domain/`, `migrations/`, `alembic.ini`, `data/synthetic/seed.py`, `tests/integration/`, `tests/db/`, `tests/support/`, `infra/initdb/`, `.mcp.json`, `.env.example`. `.github/workflows/ci.yml` gana un servicio PostgreSQL. `sql/schema_draft.sql` se conserva como referencia y como oráculo de los tests.
- Dependencias nuevas (aprobadas por el usuario): `sqlalchemy[asyncio]` (incluye `greenlet`), `alembic`, `psycopg[binary]`, `holidays` y, para los tests asíncronos, `pytest-asyncio`.
- Entorno: hace falta Docker (integración de Docker Desktop en WSL) para PostgreSQL 16.
- Los comandos de terminal los ejecuta el usuario; el agente escribe el código.
