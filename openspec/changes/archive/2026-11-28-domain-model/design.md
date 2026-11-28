# Design

## Context

El repositorio solo tiene el paquete `tallerbot` vacío y un test de humo. Pydantic v2 ya es dependencia. Este es el primer paquete de la capa `domain/`, que según `CLAUDE.md` no puede depender de infraestructura. Ver proposal.md para la motivación y `specs/domain/spec.md` para los requisitos.

## Goals / Non-Goals

**Goals:**
- Tipos que las capas posteriores (clasificador, agenda, reservas, canales) importen sin arrastrar dependencias.
- Que los errores de datos (valor inventado, fecha sin zona, duración cero) fallen al construir el objeto, no más tarde.
- Que los cálculos de tiempo sean correctos también en los cambios de hora.

**Non-Goals:**
- Persistencia: la tabla `service_types` y el mapeo a SQLAlchemy son de otro cambio. El catálogo en código será entonces la semilla de esa tabla.
- Modelo de cita (`Appointment`) y oferta de huecos: llegan con la agenda.
- Traducir mensajes de Telegram a `InboundMessage`: es tarea del adaptador.
- Cualquier regla que necesite «hoy» o la base de datos (ver «Para cambios posteriores»).

## Decisions

### 1. Ficheros del paquete

- `domain/enums.py`: `Channel`, `Intent`, `Urgency`, `ServiceType`, `AppointmentStatus`, `URGENCY_RANK` y `max_urgency`.
- `domain/catalog.py`: `ServiceInfo` y `SERVICE_CATALOG`.
- `domain/models.py`: `TimeSlot`, `InboundMessage`, `ButtonPress` y `MessageClassification`.
- `domain/__init__.py`: reexporta los nombres públicos.

`URGENCY_RANK` y `max_urgency` van con `Urgency` porque son su orden. El catálogo va aparte porque son datos de negocio y no tipos.

### 2. `StrEnum` tolerante para las listas cerradas

Un `StrEnum` es un `str`: se serializa como texto legible en JSON y en PostgreSQL, se compara con `"high"` y Pydantic rechaza cualquier valor fuera de la lista. Descartado: `Enum` normal, que exige `.value` al serializar, y `Literal[...]`, que no da un nombre (`Urgency.HIGH`) para usar en el código.

Las cinco listas heredan de una base común que implementa `_missing_` para aceptar `"HIGH"` o `" high "` (minúsculas y sin espacios en los extremos) antes de rechazar. El LLM no siempre respeta el formato exacto, y rechazar una clasificación entera por una mayúscula tira un resultado que sí es válido. Verificado con tests dentro de un modelo Pydantic (desde Python y desde JSON): Pydantic usa `_missing_` al validar, así que no hace falta un validador aparte.

### 3. Orden de urgencias en una tabla explícita

`URGENCY_RANK: Mapping[Urgency, int]` (un `MappingProxyType`, de solo lectura) y `max_urgency(a, b)` usando `max(a, b, key=URGENCY_RANK.__getitem__)`. Descartado:
- Comparar el enum directamente: orden alfabético, `"high" < "low"`.
- Depender del orden de declaración (por ejemplo con `list(Urgency).index`): funciona, pero cualquiera que reordene el enum cambia el comportamiento sin darse cuenta.
- Sobrescribir `__lt__` en el enum: rompe la expectativa de que un `str` compara como `str`.

Un test comprueba que `URGENCY_RANK` cubre todo `Urgency`, para que añadir una urgencia sin rango falle en los tests y no con un `KeyError` en producción.

### 4. Catálogo como diccionario de modelos inmutables

`ServiceInfo(name: str, duration: timedelta)` con `frozen=True` y un validador que exige `duration > 0` y múltiplo de 30 minutos. `SERVICE_CATALOG: Mapping[ServiceType, ServiceInfo]`, envuelto en `MappingProxyType` para que no se pueda modificar en tiempo de ejecución. La duración es `timedelta` para operar directamente con `TimeSlot`.

### 5. `TimeSlot`: inicio más duración, con el fin calculado

`TimeSlot(start: AwareDatetime, duration: timedelta)`, `frozen=True`, con `duration > 0` mediante `Field(gt=timedelta(0))`. Se descartó guardar inicio y fin: obliga a validar el orden, admite zonas mezcladas (inicio en Madrid y fin en otra zona) y la duración, que ya sale del catálogo, quedaría duplicada. Con inicio y duración, la hora de inicio es lo que el cliente elige y el fin es una estimación derivada.

Sumar un `timedelta` a un `datetime` con zona usa la hora de reloj, no el tiempo real, y se equivoca en las dos noches del cambio de hora. Por eso:
- `end` (propiedad) hace `(start.astimezone(UTC) + duration).astimezone(start.tzinfo)`.
- `overlaps(other)` compara en UTC: `self_start < other_end and other_start < self_end`, con todos los instantes convertidos a UTC antes de comparar. Python compara por hora de reloj dos fechas que comparten el mismo `tzinfo`, así que no se puede confiar en el `<` directo.
- La igualdad y el `hash` son los del modelo Pydantic: dos `datetime` con zona iguales en el mismo instante son iguales y tienen el mismo `hash`, aunque estén en zonas distintas. Un test lo fija.

### 6. Mensajes: `InboundMessage`, `ButtonPress`

Ambos `frozen=True`. `channel: Channel`; `chat_id` y `external_id` son `str` (el dominio no sabe si el canal usa enteros), recortados y no vacíos. `received_at: AwareDatetime`. `text` y `data` se recortan con `strip()` (cualquier espacio en blanco) antes de medir: `text` de 1 a 2000 caracteres y `data` no vacío. Las longitudes se miden con `len()` de Python, no como cuenta Telegram (UTF-16): el límite es de este sistema, y el dominio no conoce el canal. `sender_name` es opcional y una cadena vacía pasa a `None`.

### 7. `MessageClassification`

- Inmutable (`frozen=True`), igual que los mensajes.
- Obligatorios: `intent`, `urgency` y `summary` (recortado, 1 a 200). Opcionales: `service_type`, `plate`, `vehicle_description` (hasta 200), `preferred_date` (`date`) y `preferred_time` (`time`, hora local del taller sin zona).
- `preferred_time` no es un instante, sino una hora que el cliente dijo («a las 10»); quien la combine con un día la interpreta en Europe/Madrid. Por eso no choca con la regla de `CLAUDE.md` de usar zona en las fechas, que habla de instantes. `preferred_date` y `preferred_time` son independientes. Una hora que llegue con zona se rechaza: un `time` suelto, sin día, no permite comprobar que la zona sea la del taller, así que la zona del taller es la única posible.
- Regla entre campos (`model_validator(mode="after")`): `service_type` obligatorio si `intent == book_appointment`.
- Cadenas vacías o de solo espacios en `plate` y `vehicle_description` pasan a `None` con un validador `mode="before"`.
- `plate`: un `BeforeValidator` que quita todo carácter no alfanumérico y pasa a mayúsculas (si queda vacío, `None`) y comprobación posterior contra `^[0-9]{4}[BCDFGHJKLMNPRSTVWXYZ]{3}$`.
- `Field(description=...)` en cada campo, en español.
- No se valida que `preferred_date` sea futura: hace falta «hoy», y un modelo que consulta el reloj deja de ser puro y vuelve los tests dependientes de la fecha.

### 8. Tests

`tests/domain/` con un fichero por tema (`test_enums.py`, `test_catalog.py`, `test_timeslot.py`, `test_messages.py`, `test_classification.py` y `test_domain_imports.py`), con un test por escenario de la spec y `pytest.mark.parametrize` para las listas, los 16 pares de urgencias y la tabla de los nueve servicios (nombre y duración esperados, repetidos a propósito en el test: un cambio de duración obliga a tocar catálogo y test). Las fechas de los tests usan `ZoneInfo("Europe/Madrid")` y `UTC`, nunca `datetime.now()` sin zona.

El requisito «Dominio sin infraestructura» se prueba con `ast`: un test recorre los ficheros de `src/tallerbot/domain/`, extrae los módulos importados y exige que pertenezcan a la biblioteca estándar (`sys.stdlib_module_names`), a `pydantic` o a `tallerbot.domain`. Se prefiere una lista de permitidos a una de prohibidos porque esta solo detecta lo que se nos ocurrió prohibir, y funciona aunque SQLAlchemy y las demás librerías aún no estén instaladas. Otro test comprueba que el detector marca un fichero de ejemplo que importa `sqlalchemy`.

## Risks / Trade-offs

- [El catálogo en código y la futura tabla `service_types` pueden divergir] → Cuando llegue la base de datos, la tabla se siembra desde `SERVICE_CATALOG` y queda una sola fuente de verdad.
- [La validación de matrícula rechaza formatos antiguos (`M-1234-AB`)] → Es lo que pide el alcance. Si el clasificador extrae una matrícula antigua, hoy fallaría la validación de toda la clasificación; se decidirá cuando se integre el clasificador (descartar el campo o rechazar la respuesta).
- [La comprobación de `import` no ve los `import` dinámicos (`importlib.import_module`)] → Limitación conocida: no se usan en código de dominio normal, y la revisión del cambio lo cubre.
- [`ZoneInfo` necesita la base de zonas del sistema] → En Linux y en Cloud Run está disponible. Si algún entorno falla, se pregunta antes de añadir `tzdata`.
- [Contar caracteres como Python, no como Telegram] → Un mensaje con muchos emojis puede quedar a otro lado del límite de 2000 que contando en UTF-16; con un límite tan amplio no afecta a ningún caso real.

## Para cambios posteriores

Reglas que se hablaron al revisar este cambio y que no pertenecen al dominio:
- **Reprogramar sin servicio.** `reschedule_appointment` no exige `service_type`. El cambio de reprogramación buscará las citas pendientes del cliente (por chat): con una, toma su servicio; con varias, pregunta cuál; con ninguna, ofrece pedir una nueva.
- **Día preferido ya pasado.** El cambio de la reserva por Telegram, que sí conoce «hoy», debe preguntar al cliente si fue un error cuando el día cae antes de hoy en el mismo año y, si no lo fue, ofrecer ese día del año siguiente.
