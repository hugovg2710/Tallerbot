# Spec Delta

## Purpose

Fija el vocabulario común de TallerBot: intenciones, urgencias, tipos de servicio y estados de cita, el orden entre urgencias y la duración de cada servicio, para que todas las piezas usen los mismos valores.

## ADDED Requirements

### Requirement: Intenciones del cliente
El sistema SHALL definir `Intent` con exactamente estos valores de texto: `book_appointment`, `check_appointment`, `reschedule_appointment`, `cancel_appointment`, `technical_question`, `quote_request`, `vehicle_status`, `workshop_info`, `complaint`, `greeting`, `other`.

#### Scenario: Valor válido
- **WHEN** se construye `Intent("book_appointment")`
- **THEN** devuelve el miembro `Intent.BOOK_APPOINTMENT`, que además es igual a la cadena `"book_appointment"`

#### Scenario: Valor desconocido
- **WHEN** se construye `Intent("saludo")`
- **THEN** falla con `ValueError`

#### Scenario: Conjunto cerrado
- **WHEN** se listan los valores de `Intent`
- **THEN** son exactamente los 11 indicados, ni más ni menos

### Requirement: Urgencias
El sistema SHALL definir `Urgency` con exactamente estos valores de texto: `low`, `medium`, `high`, `critical`.

#### Scenario: Valor válido
- **WHEN** se construye `Urgency("critical")`
- **THEN** devuelve `Urgency.CRITICAL`, igual a la cadena `"critical"`

#### Scenario: Valor desconocido
- **WHEN** se construye `Urgency("urgent")`
- **THEN** falla con `ValueError`

### Requirement: Tipos de servicio y estados de cita
El sistema SHALL definir `ServiceType` con los valores `oil_change`, `maintenance`, `brakes`, `tyres`, `diagnosis`, `electrical`, `air_conditioning`, `pre_itv`, `other`, y `AppointmentStatus` con los valores `confirmed` y `cancelled`.

#### Scenario: Servicio válido
- **WHEN** se construye `ServiceType("pre_itv")`
- **THEN** devuelve `ServiceType.PRE_ITV`

#### Scenario: Estado desconocido
- **WHEN** se construye `AppointmentStatus("pending")`
- **THEN** falla con `ValueError`

#### Scenario: Conjuntos cerrados
- **WHEN** se listan los valores de `ServiceType` y de `AppointmentStatus`
- **THEN** son 9 y 2 respectivamente, exactamente los indicados

### Requirement: Orden de urgencias por gravedad
El sistema SHALL definir una tabla `URGENCY_RANK` que asigne a cada miembro de `Urgency` un rango entero, estrictamente creciente en el orden `low` < `medium` < `high` < `critical`. Toda comparación de gravedad SHALL basarse en esa tabla y no en el orden alfabético de los valores.

#### Scenario: Gravedad frente a orden alfabético
- **WHEN** se consultan `URGENCY_RANK[Urgency.HIGH]` y `URGENCY_RANK[Urgency.LOW]`
- **THEN** el rango de `HIGH` es mayor que el de `LOW`, aunque `"high"` sea alfabéticamente menor que `"low"`

#### Scenario: La tabla cubre todo el enum
- **WHEN** se recorren los miembros de `Urgency`
- **THEN** cada uno tiene una entrada en `URGENCY_RANK`, y los cuatro rangos son distintos

### Requirement: Urgencia máxima
El sistema SHALL ofrecer `max_urgency(a, b)`, que devuelve la más grave de dos urgencias según `URGENCY_RANK`. Con dos urgencias iguales, devuelve esa misma.

#### Scenario: La segunda es más grave
- **WHEN** se llama a `max_urgency(Urgency.LOW, Urgency.HIGH)`
- **THEN** devuelve `Urgency.HIGH`

#### Scenario: La primera es más grave
- **WHEN** se llama a `max_urgency(Urgency.CRITICAL, Urgency.MEDIUM)`
- **THEN** devuelve `Urgency.CRITICAL`

#### Scenario: Caso donde el orden alfabético falla
- **WHEN** se llama a `max_urgency(Urgency.HIGH, Urgency.MEDIUM)` y a `max_urgency(Urgency.MEDIUM, Urgency.HIGH)`
- **THEN** ambas devuelven `Urgency.HIGH`, aunque `"medium"` sea alfabéticamente mayor que `"high"`

#### Scenario: Urgencias iguales
- **WHEN** se llama a `max_urgency(Urgency.MEDIUM, Urgency.MEDIUM)`
- **THEN** devuelve `Urgency.MEDIUM`

### Requirement: Duración de cada servicio
El sistema SHALL ofrecer un catálogo `SERVICE_DURATIONS`, separado del enum, que asigne a cada `ServiceType` una duración (`timedelta`): `oil_change` 60 min, `maintenance` 120, `brakes` 90, `tyres` 60, `diagnosis` 60, `electrical` 90, `air_conditioning` 60, `pre_itv` 60, `other` 60.

#### Scenario: Duraciones concretas
- **WHEN** se consultan `SERVICE_DURATIONS[ServiceType.MAINTENANCE]` y `SERVICE_DURATIONS[ServiceType.BRAKES]`
- **THEN** devuelven 120 y 90 minutos respectivamente (`timedelta(minutes=120)` y `timedelta(minutes=90)`)

#### Scenario: El catálogo cubre todo el enum
- **WHEN** se recorren los miembros de `ServiceType`
- **THEN** cada uno tiene una duración en el catálogo, y añadir un `ServiceType` sin duración hace fallar los tests
