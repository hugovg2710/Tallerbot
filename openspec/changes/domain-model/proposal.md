# Proposal

## Why

Todas las piezas de TallerBot (clasificador de mensajes, agenda, canal de Telegram, API) necesitan hablar el mismo idioma: los mismos nombres de intenciones, urgencias y servicios, y los mismos formatos de mensaje y de hueco horario. Si cada pieza define los suyos, se desincronizan. Hay que fijar ese vocabulario ahora, antes de la sesión 7 (clasificador), que depende de `MessageClassification`.

## What Changes

- Nuevos enums `StrEnum` en `src/tallerbot/domain/enums.py`: `Intent`, `Urgency`, `ServiceType` y `AppointmentStatus`, con los valores de la sección 1.2 de la guía de la fase 1.
- Orden de urgencias por tabla (`URGENCY_RANK`) y función `max_urgency(a, b)`, porque `Urgency` hereda de `str` y compara alfabéticamente (`"high" < "low"`).
- Catálogo `SERVICE_DURATIONS`, fuera del enum, con la duración de cada `ServiceType`.
- Modelos Pydantic en `src/tallerbot/domain/models.py`: `TimeSlot`, `InboundMessage`, `ButtonPress` y `MessageClassification`.
- Exportaciones en `src/tallerbot/domain/__init__.py`.
- Tests de todos los escenarios en `tests/domain/`.
- Código ya existente en `domain/` (trabajo en curso): `TimeSlot` está escrito; `enums.py` solo tiene `Intent` y `Urgency` y deja dos `print` sueltos; `test_enums.py` espera que `Urgency` se compare con `<`, lo que contradice `URGENCY_RANK`. Esto se corrige dentro de este cambio.

Fuera de alcance: base de datos, LLM, Telegram y API. Solo tipos de Python y sus tests.

## Capabilities

### New Capabilities

- `domain-vocabulary`: enums del dominio, orden de urgencias y catálogo de duraciones de servicio.
- `time-slot`: intervalo horario semiabierto con zona horaria y comprobación de solapamiento.
- `inbound-events`: mensajes de texto y pulsaciones de botón entrantes, independientes del canal.
- `message-classification`: resultado estructurado del clasificador de mensajes.

### Modified Capabilities

Ninguna: `openspec/specs/` está vacío.

## Impact

- Código: `src/tallerbot/domain/` (`__init__.py`, `enums.py`, `models.py`) y `tests/domain/`.
- Dependencias: ninguna nueva (`pydantic` ya está en `pyproject.toml`).
- Todos los cambios futuros (clasificador, agenda, canal Telegram) importarán estos tipos; cambiar un valor de un enum después afectará a todos.
