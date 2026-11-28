# Design

## Context

Ver `proposal.md` (Why). Estado actual de `src/tallerbot/domain/`:

- `models.py`: `TimeSlot` ya escrito (inmutable, `AwareDatetime`, validación `end > start`, `overlaps`, propiedad `duration`) con tests en `tests/domain/test_models.py`.
- `enums.py`: solo `Intent` y `Urgency`, y dos `print` sueltos al final del módulo que se ejecutan al importar.
- `tests/domain/test_enums.py`: importa `max_urgency` de `enums.py` y espera `Urgency.LOW < Urgency.MEDIUM`, lo que no se cumple con un `StrEnum` simple y contradice la decisión de usar una tabla.
- No existe `domain/__init__.py` con exportaciones. `pyproject.toml` fija Python ≥ 3.12 y Pydantic ≥ 2.14, y ruff con `line-length = 300`.

## Goals / Non-Goals

**Goals:**
- Un único sitio donde viven los tipos del dominio, sin depender de ninguna otra capa.
- Que añadir un miembro a un enum sin actualizar su tabla (`URGENCY_RANK`, `SERVICE_DURATIONS`) haga fallar un test.

**Non-Goals:**
- Normalizar o validar el formato de la matrícula (queda como ejercicio posterior de la guía).
- Persistencia, serialización a base de datos, llamadas al LLM, Telegram o API.

## Decisions

1. **Orden de urgencias por tabla, no por `<`.** `URGENCY_RANK: dict[Urgency, int]` y `max_urgency(a, b)` en `enums.py`. Alternativas descartadas: sobrescribir `__lt__` en el enum (esconde que sigue siendo un `str` y compara distinto que `==`/`sorted` sobre cadenas) y `IntEnum` (se serializa como número, y el LLM y la API hablan en texto). Un test recorre `Urgency` y comprueba que cada miembro está en la tabla.
2. **Duraciones fuera del enum.** `SERVICE_DURATIONS: dict[ServiceType, timedelta]` en `enums.py`, junto a los enums que describe. Se usa `timedelta` para poder sumarlo directamente a un `datetime` al construir un `TimeSlot`. Un test comprueba que cubre todos los `ServiceType`.
3. **Limpieza y límites con `StringConstraints`.** `Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=N)]`. Pydantic quita los espacios antes de medir la longitud, que es el orden pedido. Un alias `NonEmptyStr` cubre `channel`, `chat_id`, `external_id` y `sender_name` si se informa.
4. **Identificadores como `str`.** `channel`, `chat_id` y `external_id` son `str` libres para que el dominio no dependa de Telegram. `received_at` es `AwareDatetime`, igual que `TimeSlot`.
5. **`MessageClassification`.** `intent`, `urgency` y `summary` obligatorios; el resto `| None = None`. Cada campo lleva `Field(description=...)` en español, porque el JSON Schema es el que verá el modelo en la sesión 7. `preferred_date` es `date` (sin hora).
6. **Paquete.** `domain/__init__.py` reexporta los nombres públicos con `__all__`, de modo que el resto del sistema importa de `tallerbot.domain`.

Supuestos que no estaban en la petición y que se anotan aquí para poder revisarlos:
- `sender_name` es opcional (`None` si el canal no lo da).
- `ButtonPress.data` admite de 1 a 64 caracteres, tras quitar espacios. El 64 es un valor elegido, no un requisito del cliente; es el máximo que admite Telegram para sus datos de botón y deja margen a otros canales sin que el dominio lo nombre.
- Solo `TimeSlot` es inmutable. `InboundMessage`, `ButtonPress` y `MessageClassification` no lo son.
- `plate` es texto libre sin validar en este cambio.

## Risks / Trade-offs

- [Cambiar un valor de enum después rompe a las demás piezas] → Los valores son los de la guía de la fase 1; los tests comprueban los conjuntos exactos para que el cambio sea deliberado.
- [El límite de 64 en `ButtonPress.data` puede quedarse corto para otro canal] → Es una constante en un solo sitio; subirla no cambia ningún otro tipo.
- [Dejar `plate` sin validar permite matrículas inválidas] → Es una decisión de alcance, ya anotada como ejercicio posterior.
- [`test_enums.py` actual contradice la decisión 1] → Se reescribe dentro de este cambio; no se conserva la expectativa de `<`.
