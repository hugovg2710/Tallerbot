# Proposal

## Why

Antes de tener base de datos, Telegram o LLM, el sistema necesita un vocabulario común: qué canales, tipos de mensaje, urgencias, servicios y estados de cita existen, y qué forma tienen los datos que viajan entre capas. Si cada capa usa cadenas sueltas y fechas sin zona, los errores aparecen lejos de su origen. Además, hay una regla crítica que el lenguaje no garantiza: la urgencia final es la más alta de dos, y un `StrEnum` compara alfabéticamente.

## What Changes

- Nuevo paquete `src/tallerbot/domain/`, sin dependencias de infraestructura (un test lo comprueba leyendo sus `import`).
- Listas cerradas de valores: canal (1: `telegram`), tipo de mensaje (11), urgencia (4), tipo de servicio (9) y estado de cita (2: confirmada y cancelada). Al construirlas desde un texto se ignoran mayúsculas y espacios en los extremos.
- Orden propio de las urgencias (`low < medium < high < critical`) y una operación que devuelve la más alta de dos.
- Catálogo de servicios con nombre en español y duración para cada tipo de servicio (anexo A.3 de la guía de la fase 1).
- Hueco de tiempo (`TimeSlot`): hora de inicio con zona horaria más una duración estimada; el fin se calcula. Inmutable, con detección de solapes correcta también en los cambios de hora.
- Mensaje entrante y pulsación de botón, independientes del canal.
- Clasificación de un mensaje: tipo, urgencia y resumen obligatorios; servicio obligatorio solo al pedir una cita; día y hora preferidos opcionales; matrícula normalizada y validada; descripciones de campo para su JSON Schema.

Fuera de alcance: base de datos (tablas, SQLAlchemy, Alembic), el clasificador LLM, Telegram, FastAPI y toda lógica que necesite saber qué día es hoy o qué citas tiene un cliente. Los estados `completed` y `no_show` llegan en la fase 2.

## Capabilities

### New Capabilities

- `domain`: vocabulario y reglas del dominio de las reservas (listas cerradas, orden de urgencias, catálogo de servicios, huecos de tiempo y mensajes) que el resto de capas usa sin depender de infraestructura.

### Modified Capabilities

Ninguna.

## Impact

- Código nuevo: `src/tallerbot/domain/` (`enums.py`, `catalog.py`, `models.py`, `__init__.py`) y sus tests en `tests/domain/`.
- Dependencias: ninguna nueva (Pydantic ya está en `pyproject.toml`).
- Comprobación: todos los requisitos son deterministas y se prueban con pytest. Este cambio no necesita casos en `evals/`.
- Lo usarán más adelante el clasificador (sesión 7), la agenda y las reservas.
