# Spec Delta

## ADDED Requirements

### Requirement: Periodo ocupado
Un periodo ocupado SHALL describir un tramo de la agenda de un mecánico con un tipo (cita o bloqueo), un inicio y un fin, ambos con zona horaria. El fin MUST ser posterior al inicio. El tipo MUST ser uno de los dos valores.

#### Scenario: Periodo válido
- **WHEN** se crea un periodo ocupado de tipo cita con un inicio y un fin posterior, ambos con zona horaria
- **THEN** se crea y conserva el tipo, el inicio y el fin

#### Scenario: Tipo desconocido
- **WHEN** se crea un periodo ocupado de tipo `vacation`
- **THEN** se produce un error de validación

#### Scenario: Hora sin zona
- **WHEN** se crea un periodo ocupado cuyo inicio o fin no tiene zona horaria
- **THEN** se produce un error de validación

#### Scenario: Fin no posterior al inicio
- **WHEN** se crea un periodo ocupado cuyo fin es igual o anterior al inicio
- **THEN** se produce un error de validación

### Requirement: Cita próxima
Una cita próxima SHALL describir una cita confirmada de un cliente con su identificador, su inicio y su fin con zona horaria, y el nombre del servicio. El fin MUST ser posterior al inicio y el nombre del servicio MUST NOT estar vacío.

#### Scenario: Cita próxima válida
- **WHEN** se crea una cita próxima con identificador, un inicio y un fin posterior con zona horaria y el nombre de un servicio
- **THEN** se crea y conserva todos sus valores

#### Scenario: Nombre de servicio vacío
- **WHEN** se crea una cita próxima con el nombre del servicio vacío
- **THEN** se produce un error de validación

#### Scenario: Fin no posterior al inicio
- **WHEN** se crea una cita próxima cuyo fin es igual o anterior al inicio
- **THEN** se produce un error de validación

### Requirement: Periodo ocupado y cita próxima inmutables
Un periodo ocupado y una cita próxima MUST ser inmutables una vez creados, igual que el resto de modelos de datos del dominio.

#### Scenario: Modificar un periodo ocupado
- **GIVEN** un periodo ocupado creado
- **WHEN** se intenta cambiar su inicio
- **THEN** se produce un error y el valor no cambia

#### Scenario: Modificar una cita próxima
- **GIVEN** una cita próxima creada
- **WHEN** se intenta cambiar el nombre de su servicio
- **THEN** se produce un error y el valor no cambia
