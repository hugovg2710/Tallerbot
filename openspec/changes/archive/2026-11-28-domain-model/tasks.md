# Tasks

## 1. Paquete del dominio

- [x] 1.1 Crear `src/tallerbot/domain/` con `__init__.py`, `enums.py`, `catalog.py` y `models.py`, y `tests/domain/`; verificar que `uv run python -c "import tallerbot.domain"` funciona
- [x] 1.2 Test «Dominio sin infraestructura»: recorre con `ast` los ficheros de `domain/`, exige (recorriendo también subpaquetes) que solo importen la biblioteca estándar, Pydantic o `tallerbot.domain`, y comprueba que marca un fichero de ejemplo que importa `sqlalchemy`; verificar que pasa con `uv run pytest tests/domain`

## 2. Listas cerradas y orden de urgencias

- [x] 2.1 `Channel`, `Intent`, `Urgency`, `ServiceType` y `AppointmentStatus` como `StrEnum` tolerante a mayúsculas y espacios, con tests de lista completa, valor desconocido, `HIGH` y ` brakes `, igualdad con el texto, serialización a JSON y normalización dentro de un modelo; verificar que pasan
- [x] 2.2 `URGENCY_RANK` y `max_urgency(a, b)`, con tests de orden completo, cobertura de todas las urgencias, los dos órdenes de argumentos, iguales y los 16 pares, y que `URGENCY_RANK` es de solo lectura; verificar que pasan

## 3. Catálogo de servicios

- [x] 3.1 `ServiceInfo` (inmutable, duración > 0 y múltiplo de 30) y `SERVICE_CATALOG` con los nueve servicios del anexo A.3, con tests de cobertura de todo `ServiceType`, tabla parametrizada de nombre y duración de los nueve, rechazo de 45 y 0 minutos, nombre no vacío y catálogo de solo lectura; verificar que pasan

## 4. Huecos de tiempo

- [x] 4.1 `TimeSlot` con inicio con zona y duración > 0, inmutabilidad, igualdad por instante entre zonas (Madrid y UTC), conjunto y `end` calculado en UTC (octubre y marzo), con sus tests; verificar que pasan
- [x] 4.2 `TimeSlot.overlaps()` comparando en UTC, con tests de contiguos, parcial, contenido y separados (en los dos órdenes), zonas distintas en invierno y los casos de cambio de hora de octubre y de marzo; verificar que pasan

## 5. Mensajes

- [x] 5.1 `InboundMessage` y `ButtonPress` (inmutables, `Channel`, identificadores y dato recortados y no vacíos, texto de 1 a 2000 caracteres, remitente opcional, recepción con zona), con tests de cada escenario; verificar que pasan
- [x] 5.2 Campos y reglas de `MessageClassification`: obligatorios y opcionales, resumen recortado de 1 a 200, servicio obligatorio solo en `book_appointment`, cadenas vacías a «sin valor», descripción del vehículo hasta 200 y día y hora preferidos independientes (incluido un día pasado), hora preferida sin zona e inmutabilidad, con sus tests; verificar que pasan
- [x] 5.3 Descripción de cada campo de `MessageClassification` y test de que ninguna está vacía en el esquema JSON; verificar que pasa
- [x] 5.4 Normalización y validación de la matrícula, con tests de `1234-bcd`, ` 1234.b c_d! `, `12AB`, vocal, Ñ, Q y `---`; verificar que pasan

## 6. Comprobación final

- [x] 6.1 Exportar los nombres públicos en `domain/__init__.py`; verificar que `uv run pytest`, `uv run ruff check .` y `uv run ruff format --check .` pasan sin errores

## Workflow follow-up

- `/cerrar-cambio domain-model` cuando todas las tareas estén hechas.
- Entrada del diario y `/opsx:archive` (los hace el usuario).
