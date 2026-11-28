# Spec Delta

## Purpose

Define el resultado estructurado que devuelve el clasificador de mensajes: qué quiere el cliente, cuánta urgencia tiene y un resumen, más los datos del vehículo y de la cita cuando el cliente los menciona.

## ADDED Requirements

### Requirement: Campos obligatorios y opcionales
`MessageClassification` SHALL exigir `intent` (un `Intent`), `urgency` (una `Urgency`) y `summary`. `service_type`, `plate`, `vehicle_description` y `preferred_date` son opcionales y valen `None` si no se indican.

#### Scenario: Solo los obligatorios
- **WHEN** se crea con `intent="complaint"`, `urgency="medium"` y `summary="Cliente molesto por el retraso"`
- **THEN** se crea sin error, `intent` es `Intent.COMPLAINT`, `urgency` es `Urgency.MEDIUM` y los cuatro campos opcionales son `None`

#### Scenario: Todos los campos
- **WHEN** se crea con `intent="book_appointment"`, `urgency="low"`, `service_type="oil_change"`, `plate="1234BCD"`, `vehicle_description="Seat Ibiza rojo"`, `preferred_date=date(2026, 12, 3)` y `summary="Quiere cambio de aceite el 3 de diciembre"`
- **THEN** se crea sin error y `service_type` es `ServiceType.OIL_CHANGE`

#### Scenario: Falta un obligatorio
- **WHEN** se crea sin `intent`, o sin `urgency`, o sin `summary`
- **THEN** falla con `ValidationError` en cada caso

#### Scenario: Valor fuera del enum
- **WHEN** se crea con `intent="saludo"`, o con `urgency="urgent"`, o con `service_type="wash"`
- **THEN** falla con `ValidationError` en cada caso

### Requirement: Resumen acotado
`summary` SHALL limpiarse de espacios al principio y al final y tener de 1 a 200 caracteres.

#### Scenario: Límite superior
- **WHEN** `summary` son 200 caracteres `"a"`, y en otro caso 201
- **THEN** el primero se crea sin error y el segundo falla con `ValidationError`

#### Scenario: Resumen vacío o en blanco
- **WHEN** `summary` es `""` o `"   "`
- **THEN** falla con `ValidationError` en ambos casos

#### Scenario: Espacios alrededor
- **WHEN** `summary` es `"  Pide cita  "`
- **THEN** se crea con `summary == "Pide cita"`

### Requirement: Cada campo documentado
Todos los campos de `MessageClassification` SHALL tener una descripción no vacía, para que aparezca en su JSON Schema, que es lo que verá el modelo de lenguaje.

#### Scenario: Esquema JSON
- **WHEN** se genera `MessageClassification.model_json_schema()`
- **THEN** cada una de las 7 propiedades (`intent`, `urgency`, `service_type`, `plate`, `vehicle_description`, `preferred_date`, `summary`) tiene una clave `description` con texto no vacío
