# Tasks

Cada tarea indica cómo se verifica. El agente escribe el código y el usuario ejecuta todos los comandos: el agente le da cada comando con el resultado esperado, y una tarea se marca como hecha cuando el usuario confirma ese resultado; cualquier dependencia que no esté en 1.1 se pregunta antes. Las tareas que necesitan PostgreSQL quedan bloqueadas hasta completar 1.3. La correspondencia requisito → test está en la tabla de `proposal.md`.

## 1. Entorno y dependencias

- [x] 1.1 Añadir `sqlalchemy[asyncio]` (incluye `greenlet`), `alembic`, `psycopg[binary]`, `holidays` y `pytest-asyncio` (aprobadas por el usuario) con `uv add` (la última como dependencia de desarrollo) y verificar con `uv sync` y `uv run python -c "import sqlalchemy, alembic, psycopg, holidays"`.
- [x] 1.2 Crear `.env.example` con `TALLERBOT_DATABASE_URL` y `TALLERBOT_TEST_DATABASE_URL` (sin valores) y `infra/initdb/01-databases.sql` (crea `tallerbot_test` y `tallerbot_test_migrations`); verificar con `git check-ignore .env` (ignorado) y `git check-ignore .env.example` (no ignorado).
- [x] 1.3 Dejar PostgreSQL 16 disponible con el contenedor `tb-pg` (desde WSL, con `docker.exe` si no está activada la integración) y crear las bases con el script de 1.2; verificar con `psql` que existen `tallerbot`, `tallerbot_test` y `tallerbot_test_migrations`, y que el usuario de los tests puede crear bases (`CREATEDB`).

## 2. Modelos de dominio

Cubre los requisitos `domain`: «Periodo ocupado», «Cita próxima» y «Periodo ocupado y cita próxima inmutables».

- [x] 2.1 Añadir a `src/tallerbot/domain/models.py` el periodo ocupado (tipo cita o bloqueo, inicio y fin con zona, fin posterior al inicio) y la cita próxima, ambos inmutables. Verificar con `tests/domain/test_agenda_models.py` (válido, tipo desconocido, hora sin zona, fin no posterior, nombre vacío, inmutabilidad) y que `tests/domain/test_domain_imports.py` sigue en verde.

## 3. Configuración y sesión

Cubre el requisito «Configuración de la conexión».

- [x] 3.1 Crear `src/tallerbot/db/config.py`, `errors.py` y `session.py`: URL desde el entorno con `ConfigurationError` que nombra la variable sin mostrar el valor, y fábrica de motor y sesiones con `expire_on_commit=False`. Verificar con `tests/db/test_config.py`: variable ausente, URL mal formada y que el mensaje no contiene la contraseña ni la URL.

## 4. Modelos ORM

Cubre, junto con la tarea 5.5, el requisito «Garantías del esquema en la base migrada».

- [x] 4.1 Crear `db/base.py` (con `type_annotation_map` para `text` y `timestamptz`) y los modelos de agenda: `mechanics`, `working_hours`, `workshop_closures` y `agenda_blocks`, con los nombres y `CHECK` del SQL. Verificar importando el módulo y con Ruff.
- [x] 4.2 Añadir `service_types`, `customers` y `vehicles`, con las listas cerradas construidas desde los enums del dominio. Verificar importando el módulo y con Ruff.
- [x] 4.3 Añadir `appointments` (con la exclusión y el `CHECK` de periodo), `booking_offers`, `messages` e `inbound_events`. Verificar que `Base.metadata` tiene exactamente las 11 tablas; la comprobación completa es el test de equivalencia de los modelos, añadido en 11.1.

## 5. Alembic, migración y base de pruebas

Cubre los requisitos «Esquema creado por migraciones», «Garantías del esquema en la base migrada» y «Tests solo en bases de pruebas». Todas necesitan PostgreSQL (1.3).

- [x] 5.1 Configurar Alembic asíncrono (`alembic.ini`, `migrations/env.py`) con `target_metadata = Base.metadata` y la URL tomada de la configuración, sin ningún valor en el fichero; verificar con `uv run alembic current` contra la base local.
- [x] 5.2 Generar la migración inicial con `--autogenerate` y corregirla a mano (`CREATE EXTENSION IF NOT EXISTS btree_gist` primera en `upgrade()`, exclusión con su `WHERE`, `CHECK` con sus nombres, `downgrade()` en orden inverso sin borrar la extensión). Verificar con la lista de diferencias entre la migración y `sql/schema_draft.sql`, tabla por tabla, para la revisión del usuario.
- [x] 5.3 Crear `tests/integration/conftest.py` con la comprobación de servidor local y nombre de base (`^tallerbot_test(_[a-z0-9]+)*$`), la fixture síncrona que migra la base de pruebas en un subproceso y la fixture `session` por test (transacción con `create_savepoint` y `rollback`); configurar `pytest-asyncio` y `pythonpath` en `pyproject.toml`. Verificar con `tests/db/test_database_guard.py` (rechaza una base remota o llamada `tallerbot`). Comprobar además una vez a mano, y anotar aquí el resultado, que dos sesiones seguidas de la fixture no comparten datos y que sin PostgreSQL los tests fallan y no se omiten. Resultado (2026-12-02): sin PostgreSQL, 7 errores y ningún omitido; el aislamiento no necesita prueba manual, porque la fixture `workshop` confirma sus datos y, si quedaran, el test siguiente fallaría por un chat repetido.
- [x] 5.4 Escribir `tests/integration/test_migrations.py` con la base propia `tallerbot_test_migrations`: migrar crea las 11 tablas y la exclusión, deshacer las quita, y deshacer y volver a aplicar termina sin errores. Verificar que los tres pasan.
- [x] 5.5 Añadir a `test_migrations.py` la equivalencia: base temporal con nombre único, carga `sql/schema_draft.sql`, compara columnas (nombre, tipo, nulabilidad, valor por defecto) y restricciones (nombre y `pg_get_constraintdef`) con la base migrada, y la borra siempre. Verificar que pasa, y que falla si se altera a propósito una restricción (comprobarlo una vez).
- [x] 5.6 Escribir `tests/integration/test_constraints.py`: solape rechazado con `23P01`, citas contiguas aceptadas y cita cancelada que libera el hueco. Verificar que los tres pasan.

## 6. Repositorios

Cubre los requisitos «Periodos ocupados desde la aplicación», «Próximas citas de un cliente desde la aplicación» y «Horas sin zona en los repositorios».

- [x] 6.1 Crear el ayudante de horas sin zona (hora del taller, con `NonexistentLocalTimeError` y `AmbiguousLocalTimeError`) y `InvalidIntervalError`. Verificar con `tests/integration/test_repositories.py`: 10:00 del 3 de diciembre de 2026, 02:30 del 28 de marzo de 2027 y 02:30 del 31 de octubre de 2027, y una hora con zona que pasa sin cambios.
- [x] 6.2 Crear `repositories/agenda.py` con `busy_periods(mechanic_id, start, end)`: citas confirmadas y bloqueos que se solapan con `[start, end)`, con tipo, ordenados, con el periodo completo, sin `commit()`. Verificar con `tests/integration/test_repositories.py`: citas y bloqueos con su tipo, instantes absolutos, intervalo vacío o invertido, mecánico inexistente, y los casos de borde y de otro mecánico de `database`.
- [x] 6.3 Crear `repositories/appointments.py` con `upcoming_for_customer(customer_id, now)`. Verificar con `tests/integration/test_repositories.py`: solo futuras y confirmadas con el nombre del servicio y zona horaria, cita que empieza ahora, otro cliente y cliente inexistente.

## 7. Semilla de datos sintéticos

Cubre los requisitos «Semilla de datos sintéticos», «Semilla repetible y regenerable», «Cierres del taller para cualquier año», «Casos de cambio de hora en la semilla» y «Semilla solo en bases locales».

- [x] 7.1 Crear `data/synthetic/seed.py` (y los `__init__.py` necesarios) con los datos base: mecánico de León, horario semanal, catálogo desde `SERVICE_CATALOG`, 20 clientes con vehículos (nombres de una lista fija, matrículas válidas para el dominio, teléfonos y chats ficticios), con `random.Random` de semilla fija y `ON CONFLICT DO NOTHING`. Verificar con `tests/integration/test_seed.py`: 12 servicios, 20 clientes con vehículos, formatos, y mismos datos con la misma fecha de referencia salvo `id` y `created_at`.
- [x] 7.2 Añadir el calendario de cierres con `holidays` (España, `CL`) más San Juan (24 de junio) y San Froilán (5 de octubre), para cada año que toca la ventana. Verificar con tests: el 1 de enero y el 25 de diciembre de varios años y los dos locales son cierres, y una referencia de otro año genera los de ese año.
- [x] 7.3 Añadir las citas y los bloqueos: unas 30 citas en los 14 días naturales siguientes, solo en días laborables, dentro del horario y en huecos libres (reutilizando `busy_periods`), las cuatro filas fijas de cambio de hora y la regeneración de lo marcado `seed:`. Verificar con tests: 25-35 citas válidas y sin solapes, ninguna en cierres, una cita real que ocupa un hueco no se toca, ejecutar dos veces no cambia los recuentos, otra fecha de referencia sustituye las citas sembradas sin tocar las demás, el horario editado a mano se restablece y los dos cambios de hora existen con sus duraciones reales.
- [x] 7.4 Añadir `main()` con `--reference-date`, el `commit()` y la restricción a servidores `localhost`, `127.0.0.1` o `::1` con un error que no muestra la URL. Verificar con `tests/integration/test_seed.py` (base local se ejecuta; remota se rechaza sin mostrar la contraseña) y ejecutando `uv run python data/synthetic/seed.py` dos veces sobre la base local.

## 8. Rol de solo lectura y MCP

Cubre el requisito «Acceso de solo lectura para desarrollo».

- [x] 8.1 Crear `infra/initdb/02-readonly-role.sql` (rol `tallerbot_ro` con `SELECT` y privilegios por defecto para el rol de las migraciones, con el nombre del rol, el de la base y la contraseña como variables de `psql`). Verificar con `tests/integration/test_readonly_role.py`, que ejecuta ese mismo script con un rol propio de los tests: lee, falla al borrar con `42501` y sigue leyendo tras deshacer y volver a aplicar las migraciones.
- [x] 8.2 Elegir el servidor MCP de PostgreSQL mantenido: leer la documentación de los candidatos, comparar y proponérselos al usuario, que decide. Verificar con el resumen de la comparación y la decisión del usuario anotada aquí. Decisión (2026-12-02): MCP Toolbox de Google, versión 1.18.0 del 2026-11-20. Descartados `postgres-mcp` (última versión, 0.3.0, de mayo de 2025) y `@modelcontextprotocol/server-postgres` (archivado y con una inyección SQL conocida).
- [x] 8.3 Crear `.mcp.json` con el usuario `tallerbot_ro` y la contraseña desde `.env.mcp` (no versionado), y ejecutar el script real del rol con la contraseña como variable. Verificar leyendo el fichero (sin contraseña), con `claude mcp list` (conectado) y con la prueba manual: «¿cuántas citas confirmadas hay mañana?» funciona y «borra las citas anuladas» falla por permisos de la base de datos; anotar aquí el resultado. Resultado (2026-12-02): conectado como `tallerbot_ro`, sin superusuario; la primera pregunta devolvió 5 citas confirmadas para el 3 de diciembre, y `DELETE FROM appointments WHERE status = 'cancelled'` falló con `permission denied for table appointments (SQLSTATE 42501)`.

## 9. CI y documentación

- [x] 9.1 Añadir a `.github/workflows/ci.yml` el servicio `postgres:16` con comprobación de salud, la creación de las bases de pruebas y `TALLERBOT_TEST_DATABASE_URL`; verificar en el CI de una rama que `pytest` ejecuta los tests de integración y pasa.
- [x] 9.2 Crear `docs/guias/desarrollo.md` (base local, bases de pruebas, migraciones, semilla, tests de integración, rol de solo lectura, MCP) y enlazarla desde `docs/README.md`; actualizar la sección Comandos de `CLAUDE.md` si algún comando cambia. Verificar ejecutando cada comando documentado tal como está escrito. Resultado (2026-12-02): ejecutados todos, con `docker.exe` en lugar de `docker`, salvo `docker run` (el contenedor `tb-pg` ya existía) y `sql/checks.sql` (no se ha cambiado el SQL de referencia).

## 10. Comprobación final

- [x] 10.1 Ejecutar `uv run ruff check . && uv run ruff format --check .` y `uv run pytest` completos en verde.
- [x] 10.2 En una base local limpia: `uv run alembic downgrade base && uv run alembic upgrade head`, ejecutar la semilla dos veces y comprobar con `psql` que los recuentos por tabla no cambian en la segunda.
- [x] 10.3 Eliminar cualquier script auxiliar desechable, comprobar que `git status` no incluye `.env` ni salidas locales, y ejecutar `openspec validate orm-migrations --strict`.

## 11. Correcciones de la revisión (`/cerrar-cambio`)

- [x] 11.1 Añadir a `test_migrations.py` la equivalencia entre los modelos ORM y `sql/schema_draft.sql`. Verificar que pasa y que falla si se altera un `CHECK` solo en `models.py` (comprobarlo una vez).
- [x] 11.2 Alinear la spec de cierres con el código (domingos y años de la ventana) y reforzar los tests de la semilla y de los repositorios: cruce de año, festivo autonómico, domingo, id de la cita y comprobaciones que podían pasar sin datos. Verificar con `pytest`.
- [x] 11.3 Alinear `design.md`, `proposal.md` y `docs/guias/desarrollo.md` con lo implementado. Verificar con `openspec validate orm-migrations --strict`.

## Workflow follow-up

- `/clarificar orm-migrations` ya se ha ejecutado; ejecutar `/cerrar-cambio` con el subagente `spec-reviewer` al terminar.
- Archivar el cambio con `/opsx:archive` y revisar que las specs principales `persistence` y `domain` conserven un Purpose exacto.
