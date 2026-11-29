# Proposal

## Why

La agenda del mecánico tiene que vivir en PostgreSQL, y la garantía de que no haya dos citas solapadas, ni una reserva duplicada por un reintento, tiene que darla la propia base de datos. Comprobar en la aplicación y luego insertar falla cuando dos peticiones llegan a la vez. Antes de llevar el esquema al ORM y a Alembic (sesión 3), lo diseñamos y probamos en SQL puro (sesión 2, apartado 2.8 de la guía de la fase 1). Así cada garantía es explícita y verificable, y no queda escondida detrás del ORM.

## What Changes

- `sql/schema_draft.sql` completo: las 11 tablas de la fase (`mechanics`, `working_hours`, `workshop_closures`, `agenda_blocks`, `service_types`, `customers`, `vehicles`, `appointments`, `booking_offers`, `messages` e `inbound_events`) con `btree_gist`, instantes en `timestamptz`, rangos `[)`, la restricción de exclusión de citas, la clave de idempotencia, las listas cerradas alineadas con los enums del dominio y claves foráneas que impiden borrar filas referenciadas. Sustituye el fichero actual, que solo tiene `appointments`.
- `sql/queries.sql`: las tres consultas del laboratorio (periodos ocupados de un mecánico, próximas citas de un cliente y citas de hoy en hora de Madrid), con la hora actual como parámetro.
- `sql/checks.sql`: script autocomprobado que se ejecuta contra una base vacía del contenedor `tb-pg`. Cada escenario de la spec es un bloque que lanza un error si el resultado no es el esperado.

Fuera de alcance: modelos SQLAlchemy, migraciones de Alembic, semillas, repositorios, FastAPI, el rol de solo lectura `tallerbot_ro` y el MCP de PostgreSQL. Todo eso va en la sesión 3, en otro cambio o en una ampliación de este. Tampoco entra la demostración manual de dos transacciones simultáneas (ejercicio 3 de la sesión), que no es un requisito del sistema.

## Capabilities

### New Capabilities

- `database`: esquema de PostgreSQL de la agenda, los clientes, las ofertas y los mensajes, junto con las garantías que da la propia base de datos: sin solapes, idempotencia, deduplicación, listas cerradas e integridad referencial.

### Modified Capabilities

Ninguna. Los enums de `domain` no cambian; el esquema se ajusta a ellos.

## Impact

- Ficheros nuevos o sustituidos: `sql/schema_draft.sql`, `sql/queries.sql` y `sql/checks.sql`. No se toca código de Python.
- Dependencias: ninguna nueva. Se necesitan Docker y la imagen `postgres:16`, que ya incluye `btree_gist`.
- Comprobación: todos los requisitos son deterministas y se verifican con `sql/checks.sql`. Este cambio no necesita casos en `evals/`.
- Lo usará la sesión 3 como referencia para los modelos ORM y la migración inicial.
