# Tasks

Todas las tareas las implementa el agente. Cada una indica qué revisa el usuario.

## 1. Esquema y verificación base

- [x] 1.1 Crear `sql/checks.sql` con la cabecera (comando para crear la base temporal, cargar `schema_draft.sql`, `queries.sql` y `checks.sql` con `ON_ERROR_STOP=1`, y borrarla) y el escenario «Carga limpia»; verificar que el comando de la cabecera falla con el `schema_draft.sql` actual (faltan tablas). Revisar: que el comando nunca toca la base `tallerbot`
- [x] 1.2 Completar `sql/schema_draft.sql` con las tablas de la agenda, el catálogo y los clientes (`mechanics`, `working_hours`, `workshop_closures`, `agenda_blocks`, `service_types`, `customers`, `vehicles`; `appointments` ya existe), con tipos, claves, `ON DELETE RESTRICT` y restricciones con nombre (design.md, decisiones 3 a 8); verificar que el comando de la cabecera carga el esquema hasta ahí. Revisar: cada columna y restricción frente a la tabla del apartado 2.8 de la guía
- [x] 1.3 Completar `sql/schema_draft.sql` con `booking_offers`, `messages` (con el `CHECK` de texto de 1 a 2000) e `inbound_events`, y añadir a `checks.sql` el escenario «Sin timestamp sin zona»; verificar que el comando de la cabecera pasa con las 11 tablas. Revisar: la decisión 10 de design.md (salientes solo enviados, botones en `inbound_events`)

## 2. Garantías de la agenda

- [x] 2.1 Escenarios de «Citas confirmadas sin solapes por mecánico» (solape, contiguas, otro mecánico, cancelada que libera, reactivar una que choca y cita que cruza el cambio de hora del 28 de marzo de 2027) y de «Periodos semiabiertos válidos» (rango cerrado, vacío y sin límite, en citas y en bloqueos) en `checks.sql`; verificar que el script pasa. Revisar: que cada rechazo pasa por `pg_temp.expect_error` con el SQLSTATE exacto (`23P01`, `23514`), de modo que un error distinto detiene el script
- [x] 2.2 Escenarios de «Reservas idempotentes» (clave repetida, citas sin clave y clave reutilizada tras cancelar); verificar que el script pasa
- [x] 2.3 Escenarios de «Horario semanal válido» (día 7, inicio igual o posterior al fin); verificar que el script pasa

## 3. Catálogo, listas cerradas e identidades

- [x] 3.1 Escenarios de «Duración de los servicios» (`other` sin duración, `other` con 60, `brakes` sin duración, 45 y 0 minutos); verificar que el script pasa. Revisar: que el `CHECK` refleja `SERVICE_CATALOG` en `src/tallerbot/domain/catalog.py`
- [x] 3.2 Escenarios de «Listas cerradas alineadas con el dominio» (todos los valores válidos de cada lista, los inválidos y la forma no normalizada); verificar que el script pasa. Revisar a mano: que cada lista del SQL coincide valor a valor con su enum de `src/tallerbot/domain/enums.py`
- [x] 3.3 Escenarios de «Identidades únicas» (chat repetido y ausente, en clientes y mecánicos; mismo chat como mecánico y cliente; matrícula repetida) e «Integridad referencial sin borrados en cascada» (referencia inexistente en citas y en el resto de tablas, y borrar un cliente con citas); verificar que el script pasa

## 4. Mensajes, eventos y ofertas

- [x] 4.1 Escenarios de «Mensajes sin duplicados» (incluido el texto fuera de rango), «Eventos entrantes deduplicados» y «Ofertas identificadas por UUID» (incluido cada campo obligatorio ausente); verificar que el script pasa. Revisar: que `inbound_events.status` queda sin `CHECK`

## 5. Consultas

- [x] 5.1 `busy_periods` en `sql/queries.sql` (design.md, decisión 2) y escenarios de «Consulta de periodos ocupados» (incluidos periodo completo en el borde y cita que termina en `desde`); verificar que el script pasa. Revisar: el `UNION ALL` y el orden por inicio
- [x] 5.2 `upcoming_appointments` y escenarios «Solo futuras y confirmadas» y «Cita que empieza ahora»; verificar que el script pasa
- [x] 5.3 `todays_appointments` y escenarios «Borde del día en Madrid», «Cita sin vehículo», «Cancelada no aparece», «Ordenadas por hora» y «Día del cambio de hora»; verificar que el script pasa. Revisar: el doble `AT TIME ZONE` y el `LEFT JOIN`

## 6. Comprobación final

- [x] 6.1 Ejecutar el comando de la cabecera de `checks.sql` desde cero y comprobar que hay un `OK` por cada escenario de `specs/database/spec.md`; ejecutar `uv run pytest`, `uv run ruff check .` y `uv run ruff format --check .`, que no deberían cambiar porque no se toca Python; y `openspec validate database-schema --strict`. Comprobar también que no queda ninguna base temporal en `tb-pg`

## Workflow follow-up

- `/cerrar-cambio database-schema` cuando todas las tareas estén hechas.
- Entrada del diario y `/opsx:archive` (los hace el usuario).
- Sesión 3: llevar el esquema a SQLAlchemy y Alembic (otro cambio o ampliación de este).
