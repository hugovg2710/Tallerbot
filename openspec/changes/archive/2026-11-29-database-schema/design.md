# Design

## Context

Existe `sql/schema_draft.sql` con solo la tabla `appointments`, escrita en el apartado 2.3 de la guía. Referencia tablas que aún no existen, así que hoy no se puede cargar. El contenedor local `tb-pg` (PostgreSQL 16.16, imagen oficial `postgres:16`, que incluye `btree_gist`) está en marcha. Los enums del dominio (`src/tallerbot/domain/enums.py`) y el catálogo (`catalog.py`) ya existen y son la referencia de las listas cerradas. La motivación está en proposal.md y los requisitos en `specs/database/spec.md`.

## Goals / Non-Goals

**Goals:**
- Que cada garantía de la spec la imponga una restricción de la base de datos, no una comprobación previa.
- Que la verificación sea repetible con un solo comando y sin dependencias nuevas.
- Que la sesión 3 pueda traducir el esquema al ORM y a Alembic sin tener que rediseñarlo.

**Non-Goals:**
- Índices de rendimiento, aparte de los que crean las claves primarias, `UNIQUE` y la exclusión.
- Restricciones sobre la forma del JSON de `booking_offers.slots` o el formato de la matrícula: los valida Pydantic al entrar, y la guía no pide reforzarlos en SQL.
- Prohibir que se solapen franjas de `working_hours` o bloqueos de un mismo mecánico: no rompe la agenda, porque solo suma tiempo no disponible o disponible repetido.
- Reglas que quedan para el motor de disponibilidad (sesión 5) o para la reserva (sesión 6): un bloqueo sobre una cita confirmada, que el vehículo de una cita sea del cliente de la cita, que el mecánico esté activo, que una oferta caduque después de crearse y que la cita enlace con su oferta. La base de datos solo impone lo que no depende de la lógica de reserva.
- Integrar `checks.sql` en el CI (es de `api-base`, sesión 4) y probar la concurrencia con dos sesiones (ejercicio 3 de la guía, a mano).

## Decisions

### 1. Tres ficheros con responsabilidades separadas

- `sql/schema_draft.sql`: solo DDL (extensión, tablas y restricciones), en orden de dependencias. No inserta datos.
- `sql/queries.sql`: las tres consultas del laboratorio como funciones SQL (`CREATE OR REPLACE FUNCTION ... LANGUAGE sql`). Depende del esquema.
- `sql/checks.sql`: datos sintéticos y escenarios. Depende de los dos anteriores.

Se cargan en ese orden. Mezclar DDL y datos de prueba en un solo fichero impediría reutilizar el esquema como referencia limpia en la sesión 3.

### 2. Consultas como funciones con la hora actual como parámetro

Decidido con el usuario. Firmas previstas:
- `busy_periods(p_mechanic_id bigint, p_from timestamptz, p_to timestamptz)`, que devuelve `(kind text, period tstzrange)` con `kind` igual a `appointment` o `block`. Usa `UNION ALL` de citas confirmadas y bloqueos que se solapan (`&&`) con `tstzrange(p_from, p_to, '[)')`, ordenados por `lower(period)`. No incluye los días de cierre: son días enteros y los tratará el motor de disponibilidad (sesión 5).
- `upcoming_appointments(p_customer_id bigint, p_now timestamptz)`, que devuelve las citas confirmadas con `lower(period) >= p_now` y el nombre del servicio. Una cita ya empezada no es «próxima».
- `todays_appointments(p_now timestamptz)`, que devuelve las citas confirmadas cuyo `(lower(period) AT TIME ZONE 'Europe/Madrid')::date` coincide con `(p_now AT TIME ZONE 'Europe/Madrid')::date`, con un `LEFT JOIN` a `vehicles` para que una cita sin vehículo no desaparezca.

Decidido en la revisión: `busy_periods` devuelve el periodo real de cada fila, sin recortarlo al intervalo consultado, y `upcoming_appointments` incluye la cita que empieza exactamente en `p_now`.

`p_now` es un parámetro y no `now()` para que el resultado no dependa del día en que se ejecutan las comprobaciones. Es la misma regla de «la hora actual se inyecta» que usará el resto del proyecto. Se descartaron las variables de psql porque `checks.sql` no podría comparar sus resultados sin copiar el texto de cada consulta. Se escriben en `LANGUAGE sql` y no en `plpgsql` porque son una sola consulta.

### 3. Tipos y claves

- Claves `bigint GENERATED ALWAYS AS IDENTITY`. `ALWAYS` impide fijar el id a mano. `booking_offers.id` es `uuid DEFAULT gen_random_uuid()`, que viene incluido desde PostgreSQL 13 sin extensión. Es un UUID porque el identificador de la oferta viajará en los botones y no debe poder adivinarse ni enumerarse.
- Los chat de Telegram son `text`, como `InboundMessage.chat_id` en el dominio (decidido con el usuario). Así no se ata el esquema a un canal con identificadores enteros.
- `mechanics.telegram_chat_id` y `customers.telegram_chat_id` son `NOT NULL UNIQUE` (decidido con el usuario).
- `working_hours.weekday` es `smallint` con `CHECK BETWEEN 0 AND 6`, y `start_time` y `end_time` son `time`.

### 4. Listas cerradas con `CHECK ... IN (...)`

Las listas de estado, urgencia, tipo de mensaje, código de servicio, canal y dirección se escriben como `CHECK (col IN (...))` con los mismos valores que los enums. `inbound_events.status` queda en texto libre hasta que la sesión 11 defina la deduplicación (decidido con el usuario). Se descartaron los tipos `ENUM` de PostgreSQL: añadir un valor exige `ALTER TYPE` y quitarlo es muy costoso, mientras que un `CHECK` con nombre se sustituye en una migración. `service_types.code` también lleva su `CHECK`, aunque sea la clave a la que apuntan las citas, para que un servicio inventado no pueda entrar en el catálogo.

### 5. Duración de los servicios atada a `other`

Decidido con el usuario. Un solo `CHECK`:

```
(code = 'other' AND duration_minutes IS NULL)
OR (code <> 'other' AND duration_minutes IS NOT NULL
    AND duration_minutes > 0 AND duration_minutes % 30 = 0)
```

El `IS NOT NULL` es imprescindible: con `NULL`, `duration_minutes > 0` da `NULL`, la condición entera da `NULL` y un `CHECK` solo rechaza cuando da `false`. Sin él, `brakes` sin duración entraría.

Refleja `SERVICE_CATALOG`, donde solo `other` tiene `duration=None`. La duración real de una cita `other` queda en `appointments.period`.

### 6. Exclusión, periodo válido e idempotencia

Como en el apartado 2.3: `EXCLUDE USING gist (mechanic_id WITH =, period WITH &&) WHERE (status = 'confirmed')`, un `CHECK` de rango `[)` no vacío y acotado (también en `agenda_blocks`) e `idempotency_key text UNIQUE`. Para que sea acotado, el `CHECK` exige además `NOT lower_inf(period) AND NOT upper_inf(period)` e `isfinite(lower(period)) AND isfinite(upper(period))`. Un rango sin fin, `[10:00,)`, no incluye su fin (porque no lo tiene) y pasaría el resto de la condición. `'infinity'` es para PostgreSQL un valor y no la falta de límite, así que `upper_inf` no lo detecta. En los dos casos, una cita así bloquearía al mecánico para siempre. Un `UNIQUE` sobre una columna nula admite varias filas sin clave, que es el comportamiento que pide la spec.

### 7. Claves foráneas con `ON DELETE RESTRICT` explícito

Decidido con el usuario. Se escribe `ON DELETE RESTRICT` en cada `REFERENCES`, aunque el valor por defecto (`NO ACTION`) se comporte casi igual, para que la intención quede escrita y la sesión 3 la copie al ORM. No hay cascadas: las citas y las ofertas son historial.

### 8. Restricciones con nombre

Las restricciones de `CHECK` y la exclusión llevan nombre (`<tabla>_<regla>`), para que los errores sean legibles («violates exclusion constraint "appointments_no_overlap"») y una migración pueda borrarlas o sustituirlas por nombre.

### 9. Verificación autocomprobada

Decidido con el usuario. `sql/checks.sql` se ejecuta con `psql -v ON_ERROR_STOP=1` contra una base temporal que se crea y se borra en cada ejecución. Así nunca toca la base `tallerbot`, donde trabajas a mano con `\i`. El comando completo va en la cabecera del fichero.

Cada escenario es un bloque `DO $$ ... $$`:
- Si se espera rechazo, el bloque llama al ayudante `pg_temp.expect_error(escenario, sqlstate, sentencias...)`. Este ejecuta cada sentencia, exige que falle y compara su SQLSTATE con el esperado: `23P01` (`exclusion_violation`), `23505` (`unique_violation`), `23514` (`check_violation`), `23502` (`not_null_violation`) o `23503` (`foreign_key_violation`). Si no hay error, o si llega otro distinto (una errata, por ejemplo), lanza `FALLO` y detiene el script, así que un error inesperado nunca cuenta como acierto. Se eligió un ayudante, y no repetir `EXCEPTION WHEN <condición>` en cada bloque, porque hay decenas de rechazos y la comparación es la misma.
- La sesión fija `TimeZone = 'America/New_York'`, para que el resultado no dependa de la zona del servidor. «Borde del día en Madrid» cubre los dos lados de la comparación de `todays_appointments`. Una cita a las 00:30 del día 4 en Madrid es el día 3 en UTC y en New York, lo que exige el `AT TIME ZONE` sobre la cita. Un «ahora» a las 00:15 del día 4 en Madrid es también el día 3 en esas zonas, lo que lo exige sobre `p_now`.
- Los ayudantes y los datos base (los 12 servicios del catálogo, dos mecánicos, dos clientes y un vehículo de `cust-1`) se crean una vez al principio. Las pruebas de borrado usan `cust-2`, que no tiene vehículo, para que el rechazo venga de la clave foránea que se prueba y no de otra. Cada escenario va entre `BEGIN` y `ROLLBACK`, así que no deja datos para el siguiente.
- Si se espera aceptación o un resultado, el bloque inserta o consulta y compara con `IF ... THEN RAISE EXCEPTION`.
- Cada bloque emite `RAISE NOTICE 'OK: <escenario>'`, de modo que la salida es la lista de escenarios superados. El primer fallo detiene el script.

El nombre de cada escenario en el `NOTICE` es el de la spec, para poder seguir la trazabilidad de requisito a comprobación. Los datos son sintéticos e instantes fijos con zona explícita (por ejemplo `2026-12-04 10:00 Europe/Madrid`), nunca `now()`.

### 10. Decisiones de la revisión (`/clarificar`)

- **Mensajes:** `messages` guarda los entrantes y solo los salientes enviados con éxito, con el identificador que devuelve Telegram. Las pulsaciones de botón no van a `messages`: las registra `inbound_events`. `messages.text` lleva un `CHECK` de 1 a 2000 caracteres, como `MessageText` en el dominio.
- **Nombre de columna:** se mantiene `telegram_chat_id`, el de la guía, aunque sea `text`. Si se añade otro canal, la sesión que lo haga decidirá el renombrado.
- **Chat compartido:** un mismo chat puede ser a la vez mecánico y cliente (el mecánico puede probar el bot como cliente). La unicidad es por tabla.
- **Cita sin oferta:** `appointments` no guarda de qué oferta sale. La validación de «oferta vigente, del mismo chat y hueco libre» es de `booking` (sesión 6); si hace falta el enlace, será una columna opcional en una migración.
- **Más estricta que el dominio:** la spec `domain` permite entradas de catálogo sin duración; la base solo lo permite a `other`. Es deliberado: cualquier otro servicio sin duración haría imposible calcular huecos.
- **Valores normalizados:** la base acepta solo minúsculas sin espacios. La normalización de `"HIGH"` es de Python, antes de llegar a la base.
- **Clave de idempotencia:** una cita cancelada conserva su clave, así que reservar de nuevo exige otra clave. Una clave identifica una intención, no un hueco.

## Risks / Trade-offs

- [Las listas cerradas están duplicadas en SQL y en los enums de Python] → Se aceptan en el borrador. En la sesión 3 el ORM y la migración generarán los `CHECK` a partir de los enums, y esta duplicación desaparece. Hasta entonces, la tarea correspondiente revisa la coincidencia a mano.
- [La concurrencia no se prueba en `checks.sql`, porque un script es una sola sesión] → La garantía es la restricción de exclusión, que sí se prueba. La demostración con dos sesiones es el ejercicio 3 de la guía y se hace a mano.
- [En este WSL, `docker` no está disponible y se usa `docker.exe`] → La cabecera de `checks.sql` documenta el comando con `docker`. Con `docker.exe` funciona igual.
- [`todays_appointments` lleva la zona `'Europe/Madrid'` fija en SQL] → Es un nombre de zona, no un desfase, así que respeta el cambio de hora. Cuando la consulta pase a un repositorio (sesión 3), la zona vendrá de la configuración.

## Migration Plan

No aplica: no hay base de datos desplegada. El borrador no se ejecuta en producción; la sesión 3 lo convierte en la migración inicial de Alembic.
