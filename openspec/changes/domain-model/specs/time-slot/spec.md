# Spec Delta

## Purpose

Representa un hueco horario de la agenda como un intervalo semiabierto con zona horaria, y permite saber si dos huecos se pisan, sin confundir los huecos contiguos con solapados.

## ADDED Requirements

### Requirement: Intervalo semiabierto con zona horaria
Un `TimeSlot` SHALL tener `start` y `end`, ambos con zona horaria, y representar el intervalo semiabierto `[start, end)`. El sistema MUST rechazar un `TimeSlot` cuyo `end` no sea posterior a `start`, con un mensaje que lo explique.

#### Scenario: Hueco válido
- **WHEN** se crea un `TimeSlot` de las 10:00 a las 11:00 del 30-11-2026 en UTC
- **THEN** se crea sin error y su duración es de 1 hora

#### Scenario: Fin anterior al inicio
- **WHEN** se crea un `TimeSlot` con `start` a las 11:00 y `end` a las 10:00
- **THEN** falla con `ValidationError` y un mensaje que indica que `end` debe ser posterior a `start`

#### Scenario: Fin igual al inicio
- **WHEN** se crea un `TimeSlot` con `start` y `end` ambos a las 10:00
- **THEN** falla con `ValidationError` por el mismo motivo

#### Scenario: Fecha sin zona horaria
- **WHEN** se crea un `TimeSlot` con `start=datetime(2026, 11, 30, 10)` y `end=datetime(2026, 11, 30, 11)`, sin zona horaria
- **THEN** falla con `ValidationError`

### Requirement: Un hueco no se puede modificar
Un `TimeSlot` SHALL ser inmutable una vez creado.

#### Scenario: Asignar un campo
- **WHEN** se intenta asignar `slot.end` en un `TimeSlot` ya creado
- **THEN** falla con `ValidationError` y el hueco conserva sus valores originales

### Requirement: Solapamiento de huecos
`TimeSlot.overlaps(other)` SHALL devolver `True` si los dos intervalos comparten algún instante, y `False` en caso contrario. Dos huecos contiguos, donde el fin de uno es el inicio del otro, MUST NOT considerarse solapados. El resultado SHALL ser simétrico.

Referencia: el hueco propio es de 10:00 a 12:00.

#### Scenario: Contiguo por delante
- **WHEN** el otro hueco es de 08:00 a 10:00
- **THEN** `overlaps` devuelve `False`

#### Scenario: Contiguo por detrás
- **WHEN** el otro hueco es de 12:00 a 14:00
- **THEN** `overlaps` devuelve `False`

#### Scenario: Totalmente separado
- **WHEN** el otro hueco es de 13:00 a 14:00, o de 08:00 a 09:00
- **THEN** `overlaps` devuelve `False` en ambos casos

#### Scenario: Pisa el principio o el final
- **WHEN** el otro hueco es de 09:00 a 11:00, o de 11:00 a 13:00
- **THEN** `overlaps` devuelve `True` en ambos casos

#### Scenario: Idéntico, contenido o contenedor
- **WHEN** el otro hueco es de 10:00 a 12:00, de 10:00 a 11:00 o de 09:00 a 13:00
- **THEN** `overlaps` devuelve `True` en los tres casos

#### Scenario: Simetría
- **WHEN** se comprueba `a.overlaps(b)` y `b.overlaps(a)` para cualquiera de los casos anteriores
- **THEN** los dos resultados son iguales
