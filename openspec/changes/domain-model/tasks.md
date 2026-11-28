# Tasks

Reparto: `[yo]` lo escribe Hugo; `[agente]` lo escribe el agente.

## 1. Enums y orden de urgencias

- [ ] 1.1 [yo] Completar `enums.py` con `Intent`, `Urgency`, `ServiceType` y `AppointmentStatus` con los valores exactos de la spec, y quitar los dos `print` sueltos. Verificar con `uv run python -c "import tallerbot.domain.enums"` sin salida por pantalla.
- [ ] 1.2 [yo] Añadir `URGENCY_RANK` y `max_urgency(a, b)` en `enums.py`. Verificar con el test de 1.4 de los 16 pares de urgencias.
- [ ] 1.3 [agente] Añadir `SERVICE_DURATIONS` (`dict[ServiceType, timedelta]`) en `enums.py` con las duraciones de la spec.
- [ ] 1.4 [agente] Reescribir `tests/domain/test_enums.py`: quitar la expectativa de `<` entre urgencias; cubrir cada escenario de `domain-vocabulary` (valores, `ValueError` con valores desconocidos, conjuntos exactos, todas las urgencias en `URGENCY_RANK` con rangos distintos, `max_urgency` en los 16 pares incluido `HIGH`/`MEDIUM` en ambos órdenes, y todos los `ServiceType` en `SERVICE_DURATIONS`). Verificar con `uv run pytest tests/domain/test_enums.py`.

## 2. TimeSlot

- [x] 2.1 [yo] Validación de `TimeSlot` (zona horaria obligatoria, `end > start`) en `models.py`, ya escrita. Verificar leyendo los tests de `test_models.py` de fin igual o anterior al inicio y de fecha sin zona.
- [x] 2.2 [yo] `TimeSlot.overlaps` como intervalo semiabierto, ya escrita. Verificar con el test parametrizado de 9 casos y su simetría en `test_models.py`.
- [x] 2.3 [agente] Añadir a `tests/domain/test_models.py` el test de inmutabilidad (asignar `slot.end` falla con `ValidationError` y el valor no cambia). Verificar con `uv run pytest tests/domain/test_models.py`.

## 3. Eventos entrantes

- [ ] 3.1 [yo] `InboundMessage` en `models.py`: campos de la spec, `text` con limpieza de espacios y límites 1 a 2000, `received_at` con zona horaria. Verificar con los tests de 3.3.
- [ ] 3.2 [yo] `ButtonPress` en `models.py`: mismos identificadores y hora, `data` con limpieza y límites 1 a 64. Verificar con los tests de 3.3.
- [ ] 3.3 [agente] Tests en `tests/domain/test_models.py` de todos los escenarios de `inbound-events` (espacios alrededor, vacío, solo espacios, 2000 y 2001, espacios que no cuentan, identificadores vacíos, canal libre `"whatsapp"`, `sender_name` ausente, hora sin zona, `data` de 64 y 65). Verificar con `uv run pytest tests/domain/test_models.py`.

## 4. MessageClassification

- [ ] 4.1 [agente] `MessageClassification` en `models.py` con campos obligatorios y opcionales de la spec, `summary` de 1 a 200 con limpieza y `Field(description=...)` en cada campo. Verificar con los tests de 4.2.
- [ ] 4.2 [agente] Tests de todos los escenarios de `message-classification` (solo obligatorios, todos los campos, falta cada obligatorio, valores fuera del enum, `summary` de 200 y 201, vacío, en blanco, espacios, y una descripción no vacía por cada propiedad de `model_json_schema()`). Verificar con `uv run pytest tests/domain/test_models.py`.

## 5. Paquete y comprobación final

- [ ] 5.1 [agente] Reexportar en `src/tallerbot/domain/__init__.py` (con `__all__`) los enums, `URGENCY_RANK`, `max_urgency`, `SERVICE_DURATIONS` y los cuatro modelos. Verificar con un test `from tallerbot.domain import ...` de cada nombre.
- [ ] 5.2 [agente] Comprobación integral: `uv run pytest` y `uv run ruff check src tests` terminan sin errores, y `uv run ruff format --check src tests` no pide cambios.
