# Spec Delta

## Purpose

Define los eventos que entran al sistema desde cualquier canal, un mensaje de texto y la pulsación de un botón, con límites y limpieza de espacios que no dependen de ningún canal concreto.

## ADDED Requirements

### Requirement: Mensaje entrante independiente del canal
`InboundMessage` SHALL tener `channel`, `chat_id`, `external_id`, `text`, `sender_name` y `received_at`. `channel`, `chat_id` y `external_id` son cadenas de texto libres: el modelo MUST NOT conocer ningún canal concreto. `sender_name` es opcional. `received_at` MUST llevar zona horaria.

#### Scenario: Mensaje completo de un canal cualquiera
- **WHEN** se crea un `InboundMessage` con `channel="whatsapp"`, `chat_id="123"`, `external_id="m-9"`, `text="Hola"`, `sender_name="Ana"` y `received_at` con zona horaria UTC
- **THEN** se crea sin error y conserva esos valores

#### Scenario: Sin nombre de remitente
- **WHEN** se crea un `InboundMessage` igual que el anterior pero sin `sender_name`
- **THEN** se crea sin error y `sender_name` es `None`

#### Scenario: Hora sin zona horaria
- **WHEN** se crea un `InboundMessage` con `received_at=datetime(2026, 11, 30, 10, 0)` sin zona horaria
- **THEN** falla con `ValidationError`

#### Scenario: Identificadores vacíos
- **WHEN** se crea un `InboundMessage` con `chat_id=""`, o con `channel="   "`, o con `external_id=""`
- **THEN** falla con `ValidationError` en cada caso

### Requirement: Texto del mensaje limpio y acotado
El sistema SHALL quitar los espacios al principio y al final de `text` y después exigir una longitud de 1 a 2000 caracteres, de modo que un texto de solo espacios queda vacío y se rechaza.

#### Scenario: Espacios alrededor
- **WHEN** `text` es `"  hola  "`
- **THEN** el mensaje se crea con `text == "hola"`

#### Scenario: Texto vacío
- **WHEN** `text` es `""`
- **THEN** falla con `ValidationError`

#### Scenario: Solo espacios
- **WHEN** `text` es `"     "` (cinco espacios)
- **THEN** falla con `ValidationError`

#### Scenario: Límite superior
- **WHEN** `text` son 2000 caracteres `"a"`, y en otro caso 2001
- **THEN** el primero se crea sin error y el segundo falla con `ValidationError`

#### Scenario: Los espacios no cuentan para el límite
- **WHEN** `text` es un espacio, 2000 caracteres `"a"` y otro espacio (2002 en total)
- **THEN** se crea sin error y `len(text) == 2000`

### Requirement: Pulsación de botón entrante
`ButtonPress` SHALL tener `channel`, `chat_id`, `external_id`, `data` y `received_at`, con las mismas reglas que `InboundMessage` para los identificadores y la hora. `data` SHALL limpiarse de espacios y tener de 1 a 64 caracteres.

#### Scenario: Pulsación válida
- **WHEN** se crea un `ButtonPress` con `data="  slot:2026-11-30T10:00  "` y el resto de campos válidos
- **THEN** se crea sin error y `data == "slot:2026-11-30T10:00"`

#### Scenario: Datos vacíos o en blanco
- **WHEN** `data` es `""` o `"   "`
- **THEN** falla con `ValidationError` en ambos casos

#### Scenario: Límite de datos
- **WHEN** `data` son 64 caracteres `"a"`, y en otro caso 65
- **THEN** el primero se crea sin error y el segundo falla con `ValidationError`

#### Scenario: Hora sin zona horaria
- **WHEN** se crea un `ButtonPress` con `received_at` sin zona horaria
- **THEN** falla con `ValidationError`
