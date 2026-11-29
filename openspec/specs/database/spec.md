# database Specification

## Purpose

Define el esquema de PostgreSQL de TallerBot (agenda, clientes, ofertas y mensajes) y las garantías que da la propia base de datos: sin solapes de citas, reservas idempotentes, deduplicación, listas cerradas e integridad referencial.

## Requirements

### Requirement: Esquema cargable en una base vacía
El esquema SHALL poder cargarse completo y sin errores en una base de datos vacía de PostgreSQL 16, activando él mismo la extensión `btree_gist` que necesita.

#### Scenario: Carga limpia
- **WHEN** se ejecuta el esquema en una base de datos vacía
- **THEN** termina sin errores y existen las tablas `mechanics`, `working_hours`, `workshop_closures`, `agenda_blocks`, `service_types`, `customers`, `vehicles`, `appointments`, `booking_offers`, `messages` e `inbound_events`

### Requirement: Instantes con zona horaria
Toda columna que guarde un instante MUST ser `timestamptz` o un rango `tstzrange`. Ninguna columna del esquema SHALL usar `timestamp` sin zona.

#### Scenario: Sin timestamp sin zona
- **WHEN** se buscan en el esquema columnas de tipo `timestamp without time zone`
- **THEN** no hay ninguna

### Requirement: Citas confirmadas sin solapes por mecánico
La base de datos MUST rechazar una cita confirmada cuyo periodo se solape con otra cita confirmada del mismo mecánico, con el error `23P01` (`exclusion_violation`). Las citas canceladas no bloquean, y los mecánicos distintos no se bloquean entre sí.

#### Scenario: Solape rechazado
- **GIVEN** una cita confirmada del mecánico 1 de 10:00 a 11:00
- **WHEN** se inserta otra cita confirmada del mecánico 1 de 10:30 a 11:30
- **THEN** la base de datos la rechaza con el error `23P01`

#### Scenario: Citas contiguas aceptadas
- **GIVEN** una cita confirmada del mecánico 1 de 10:00 a 11:00
- **WHEN** se inserta otra cita confirmada del mecánico 1 de 11:00 a 12:00
- **THEN** se guarda

#### Scenario: Otro mecánico a la misma hora
- **GIVEN** una cita confirmada del mecánico 1 de 10:00 a 11:00
- **WHEN** se inserta una cita confirmada del mecánico 2 de 10:00 a 11:00
- **THEN** se guarda

#### Scenario: Una cita cancelada libera el hueco
- **GIVEN** una cita del mecánico 1 de 10:00 a 11:00 que pasa a `cancelled`
- **WHEN** se inserta otra cita confirmada del mecánico 1 de 10:00 a 11:00
- **THEN** se guarda

#### Scenario: Reactivar una cita que choca
- **GIVEN** una cita cancelada y otra confirmada del mismo mecánico en el mismo periodo
- **WHEN** la cancelada se cambia a `confirmed`
- **THEN** la base de datos rechaza el cambio con el error `23P01`

#### Scenario: Cita que cruza el cambio de hora
- **GIVEN** una cita confirmada del mecánico 1 el 28 de marzo de 2027 de 01:30 a 03:30 hora de Madrid (por el cambio de hora de ese día, la cita dura solo una hora real)
- **WHEN** se inserta otra cita confirmada del mismo mecánico de 03:00 a 04:00 hora de Madrid
- **THEN** la base de datos la rechaza con el error `23P01`, y una de 03:30 a 04:30 se guarda

### Requirement: Periodos semiabiertos válidos
Los periodos de citas y de bloqueos de agenda MUST ser rangos acotados (con inicio y fin) y no vacíos, que incluyen su inicio y excluyen su fin (`[)`). Cualquier otro rango MUST rechazarse.

#### Scenario: Rango cerrado rechazado
- **WHEN** se inserta una cita o un bloqueo con un periodo `[10:00, 11:00]`
- **THEN** la base de datos lo rechaza

#### Scenario: Rango vacío rechazado
- **WHEN** se inserta una cita o un bloqueo cuyo inicio y fin coinciden
- **THEN** la base de datos lo rechaza

#### Scenario: Rango sin límite rechazado
- **WHEN** se inserta una cita o un bloqueo sin fin (`[10:00,)`), sin inicio (`(,11:00)`) o con un límite infinito (`[10:00, infinity)`, `[-infinity, 11:00)`)
- **THEN** la base de datos lo rechaza

### Requirement: Reservas idempotentes
La clave de idempotencia de una cita MUST ser única: una segunda cita con la misma clave se rechaza. Las citas sin clave no entran en conflicto entre sí.

#### Scenario: Clave repetida
- **GIVEN** una cita con la clave de idempotencia `offer-1:slot-0`
- **WHEN** se inserta otra cita, sin solape, con la misma clave
- **THEN** la base de datos la rechaza con el error `23505` (`unique_violation`)

#### Scenario: Citas sin clave
- **WHEN** se insertan dos citas sin solape y sin clave de idempotencia
- **THEN** se guardan las dos

#### Scenario: Clave reutilizada tras cancelar
- **GIVEN** una cita con la clave `offer-1:slot-0` que pasa a `cancelled`
- **WHEN** se inserta otra cita, sin solape, con la misma clave
- **THEN** la base de datos la rechaza con el error `23505`

### Requirement: Listas cerradas alineadas con el dominio
Las columnas de estado de cita, urgencia, tipo de mensaje, código de servicio, canal y dirección del mensaje MUST aceptar solo los valores de los enums del dominio (`AppointmentStatus`, `Urgency`, `Intent`, `ServiceType` y `Channel`) o `in`/`out` para la dirección, siempre en su forma normalizada en minúsculas. El estado de un evento entrante es texto libre.

#### Scenario: Valores válidos aceptados
- **WHEN** se insertan filas con cada valor de cada lista cerrada
- **THEN** se guardan

#### Scenario: Valor fuera de la lista
- **WHEN** se inserta una cita con estado `completed`, una urgencia `urgent`, un mensaje con canal `whatsapp` o con dirección `both`, o un servicio con código `painting`
- **THEN** la base de datos lo rechaza

#### Scenario: Forma no normalizada
- **WHEN** se inserta una cita con la urgencia `HIGH` o con el estado ` confirmed `
- **THEN** la base de datos la rechaza

### Requirement: Duración de los servicios
El servicio `other` MUST guardarse sin duración, porque la decide el mecánico al proponer la cita. Los demás servicios MUST tener una duración mayor que cero y múltiplo de 30 minutos.

#### Scenario: other sin duración
- **WHEN** se inserta el servicio `other` sin duración
- **THEN** se guarda

#### Scenario: other con duración
- **WHEN** se inserta el servicio `other` con 60 minutos
- **THEN** la base de datos lo rechaza

#### Scenario: Servicio sin duración
- **WHEN** se inserta el servicio `brakes` sin duración
- **THEN** la base de datos lo rechaza

#### Scenario: Duración no múltiplo de 30
- **WHEN** se inserta un servicio con 45 o 0 minutos
- **THEN** la base de datos lo rechaza

### Requirement: Horario semanal válido
Cada franja de horario MUST tener un día de la semana entre 0 (lunes) y 6 (domingo) y una hora de inicio anterior a la de fin.

#### Scenario: Día fuera de rango
- **WHEN** se inserta una franja con el día 7
- **THEN** la base de datos la rechaza

#### Scenario: Inicio no anterior al fin
- **WHEN** se inserta una franja de 14:00 a 9:00 o de 9:00 a 9:00
- **THEN** la base de datos la rechaza

### Requirement: Identidades únicas
Cada mecánico y cada cliente MUST tener un chat de Telegram obligatorio y único dentro de su tabla. Cada matrícula de vehículo MUST ser única.

#### Scenario: Chat repetido
- **WHEN** se insertan dos clientes, o dos mecánicos, con el mismo chat de Telegram
- **THEN** la base de datos rechaza el segundo

#### Scenario: Chat ausente
- **WHEN** se inserta un cliente o un mecánico sin chat de Telegram
- **THEN** la base de datos lo rechaza

#### Scenario: Matrícula repetida
- **WHEN** se insertan dos vehículos con la misma matrícula
- **THEN** la base de datos rechaza el segundo

#### Scenario: Mismo chat como mecánico y cliente
- **WHEN** se inserta un mecánico y un cliente con el mismo chat de Telegram
- **THEN** se guardan los dos

### Requirement: Integridad referencial sin borrados en cascada
Toda referencia a otra fila MUST apuntar a una fila existente. Una fila referenciada por otras MUST NOT poder borrarse: las citas y las ofertas son historial.

#### Scenario: Referencia inexistente
- **WHEN** se inserta una cita con un mecánico, un cliente o un servicio que no existe
- **THEN** la base de datos la rechaza

#### Scenario: Referencia inexistente en otras tablas
- **WHEN** se inserta un vehículo con un cliente inexistente, una franja de horario o un bloqueo con un mecánico inexistente, o una oferta con un cliente o un servicio inexistente
- **THEN** la base de datos lo rechaza

#### Scenario: Borrar un cliente con citas
- **GIVEN** un cliente con una cita
- **WHEN** se intenta borrar el cliente
- **THEN** la base de datos lo rechaza y la cita sigue existiendo

### Requirement: Mensajes sin duplicados
Un mensaje MUST ser único por canal, dirección e identificador externo. El mismo identificador externo sí puede aparecer una vez como entrante y otra como saliente. El texto MUST tener entre 1 y 2000 caracteres.

#### Scenario: Texto fuera de rango
- **WHEN** se guarda un mensaje con el texto vacío o con 2001 caracteres
- **THEN** la base de datos lo rechaza

#### Scenario: Mensaje repetido
- **WHEN** se guarda dos veces un mensaje entrante de `telegram` con el mismo identificador externo
- **THEN** la base de datos rechaza el segundo

#### Scenario: Mismo identificador en las dos direcciones
- **WHEN** se guardan un mensaje entrante y uno saliente con el mismo identificador externo
- **THEN** se guardan los dos

### Requirement: Eventos entrantes deduplicados
Un evento entrante MUST ser único por canal e identificador de evento, de modo que el mismo evento no se registra dos veces.

#### Scenario: Evento repetido
- **WHEN** se registra dos veces el evento `123` de `telegram`
- **THEN** la base de datos rechaza el segundo

### Requirement: Ofertas identificadas por UUID
Cada oferta de huecos MUST recibir un identificador UUID generado por la base de datos y MUST guardar el cliente, el chat, el servicio, la urgencia, los huecos y la caducidad.

#### Scenario: Identificador generado
- **WHEN** se inserta una oferta sin indicar su identificador
- **THEN** se guarda con un UUID generado y sin consumir

#### Scenario: Oferta sin caducidad
- **WHEN** se inserta una oferta sin fecha de caducidad
- **THEN** la base de datos la rechaza

#### Scenario: Campo obligatorio ausente
- **WHEN** se inserta una oferta sin cliente, sin chat, sin servicio, sin urgencia o sin huecos
- **THEN** la base de datos la rechaza

### Requirement: Consulta de periodos ocupados
Dado un mecánico y un intervalo `[desde, hasta)`, el sistema SHALL devolver, en una sola consulta y ordenados por inicio, los periodos de sus citas confirmadas y de sus bloqueos que se solapan con el intervalo, indicando de qué tipo es cada uno.

#### Scenario: Citas y bloqueos juntos
- **GIVEN** un mecánico con un bloqueo, una cita confirmada posterior al bloqueo y una cita cancelada dentro del intervalo, y otra cita fuera de él
- **WHEN** se consultan sus periodos ocupados
- **THEN** se obtienen el bloqueo y la cita confirmada, ordenados por inicio, y no la cancelada ni la de fuera

#### Scenario: Otro mecánico
- **WHEN** se consultan los periodos ocupados de un mecánico
- **THEN** no aparecen citas ni bloqueos de otros mecánicos

#### Scenario: Periodo completo en el borde
- **GIVEN** una cita de 9:30 a 10:30 y un intervalo consultado de 10:00 a 12:00
- **WHEN** se consultan los periodos ocupados
- **THEN** se obtiene la cita con su periodo completo `[9:30, 10:30)`, sin recortar

#### Scenario: Cita que termina donde empieza el intervalo
- **GIVEN** una cita de 9:00 a 10:00 y un intervalo consultado de 10:00 a 12:00
- **WHEN** se consultan los periodos ocupados
- **THEN** la cita no aparece

### Requirement: Consulta de próximas citas de un cliente
Dado un cliente y un instante «ahora», el sistema SHALL devolver sus citas confirmadas que empiezan en ese instante o después, ordenadas por inicio y con el nombre del servicio.

#### Scenario: Solo futuras y confirmadas
- **GIVEN** un cliente con una cita pasada, una futura confirmada y una futura cancelada
- **WHEN** se consultan sus próximas citas
- **THEN** se obtiene solo la futura confirmada, con el nombre de su servicio

#### Scenario: Cita que empieza ahora
- **GIVEN** una cita confirmada que empieza exactamente en el instante «ahora»
- **WHEN** se consultan las próximas citas del cliente
- **THEN** la cita aparece

### Requirement: Consulta de citas de hoy en hora de Madrid
Dado un instante «ahora», el sistema SHALL devolver las citas confirmadas cuyo inicio cae en el mismo día, en hora de Europe/Madrid, con el nombre del cliente, la matrícula (si la cita tiene vehículo) y el nombre del servicio, ordenadas por hora.

#### Scenario: Borde del día en Madrid
- **GIVEN** una cita que empieza a las 00:30 del 4 de diciembre de 2026 en Madrid (23:30 UTC del día 3) y otra a las 00:30 del día 5 en Madrid
- **WHEN** se consultan las citas de hoy con el instante «ahora» a las 12:00 o a las 00:15 del día 4 en Madrid (este último, aún día 3 en UTC)
- **THEN** en los dos casos se obtiene la del día 4 y no la del día 5

#### Scenario: Cita sin vehículo
- **GIVEN** una cita de hoy sin vehículo
- **WHEN** se consultan las citas de hoy
- **THEN** aparece, con la matrícula vacía

#### Scenario: Cancelada no aparece
- **GIVEN** una cita de hoy cancelada y otra confirmada
- **WHEN** se consultan las citas de hoy
- **THEN** solo aparece la confirmada

#### Scenario: Ordenadas por hora
- **GIVEN** dos citas de hoy insertadas en orden inverso, a las 11:00 y a las 9:00
- **WHEN** se consultan las citas de hoy
- **THEN** aparece primero la de las 9:00

#### Scenario: Día del cambio de hora
- **GIVEN** el instante «ahora» del 28 de marzo de 2027 a las 20:00 en Madrid y dos citas ese día, a las 01:00 (antes del cambio) y a las 03:30 (después)
- **WHEN** se consultan las citas de hoy
- **THEN** aparecen las dos, la de las 01:00 primero
