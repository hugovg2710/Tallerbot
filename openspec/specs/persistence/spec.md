# persistence Specification

## Purpose

Define cómo la aplicación accede a la base de datos de TallerBot: un esquema que se crea y se deshace con migraciones versionadas, una conexión configurada sin exponer secretos, consultas asíncronas centralizadas, datos sintéticos repetibles de un taller de León y pruebas contra PostgreSQL real.

## Requirements

### Requirement: Esquema creado por migraciones
Aplicar las migraciones sobre una base de datos vacía de PostgreSQL 16 MUST crear el esquema completo de la capacidad `database`, activando la extensión `btree_gist`. Las migraciones MUST poder deshacerse hasta una base sin tablas de la aplicación y volver a aplicarse. Tras deshacerlas pueden quedar la extensión y el registro de versiones de las migraciones.

#### Scenario: Migrar una base vacía
- **WHEN** se aplican todas las migraciones sobre una base de datos vacía
- **THEN** termina sin errores, existen las 11 tablas de la capacidad `database` y la restricción de exclusión de citas, y la versión aplicada queda registrada

#### Scenario: Deshacer deja la base sin tablas de la aplicación
- **GIVEN** una base de datos migrada
- **WHEN** se deshacen todas las migraciones
- **THEN** no queda ninguna de las 11 tablas

#### Scenario: Deshacer y volver a aplicar
- **GIVEN** una base de datos migrada
- **WHEN** se deshacen todas las migraciones y se vuelven a aplicar
- **THEN** ambas operaciones terminan sin errores

### Requirement: Garantías del esquema en la base migrada
La base de datos creada por las migraciones MUST cumplir todos los requisitos de la capacidad `database`. Sus tablas, columnas y restricciones (nombre y definición) MUST ser equivalentes a las del esquema de referencia `sql/schema_draft.sql`.

#### Scenario: Equivalencia con el esquema de referencia
- **GIVEN** una base creada por las migraciones y otra creada con el esquema de referencia
- **WHEN** se comparan sus tablas, columnas y restricciones
- **THEN** no hay ninguna diferencia

#### Scenario: Equivalencia de los modelos de la aplicación
- **GIVEN** una base creada a partir de los modelos de la aplicación y otra creada con el esquema de referencia
- **WHEN** se comparan sus tablas, columnas y restricciones
- **THEN** no hay ninguna diferencia

#### Scenario: Reglas de solape en la base migrada
- **GIVEN** una base creada por las migraciones
- **WHEN** se prueban los escenarios «Solape rechazado», «Citas contiguas aceptadas» y «Una cita cancelada libera el hueco» de `database`
- **THEN** los tres dan el resultado que `database` describe

### Requirement: Configuración de la conexión
La aplicación MUST leer la URL de la base de datos de una variable de entorno. Si la variable falta o está mal formada, MUST fallar con un error claro que nombre la variable y que nunca incluya su valor, para no exponer usuario ni contraseña.

#### Scenario: Variable sin definir
- **WHEN** se configura la conexión sin la variable de la URL
- **THEN** se produce un error que nombra la variable

#### Scenario: URL mal formada
- **WHEN** la variable contiene una URL con contraseña y un esquema no admitido
- **THEN** se produce un error que nombra la variable y su texto no contiene la contraseña ni la URL

### Requirement: Periodos ocupados desde la aplicación
La aplicación SHALL obtener, de forma asíncrona, los periodos ocupados de un mecánico en un intervalo `[desde, hasta)` con las mismas reglas que el requisito «Consulta de periodos ocupados» de `database`, indicando de qué tipo es cada uno (cita o bloqueo) y con instantes con zona horaria. Un intervalo cuyo inicio no es anterior a su fin MUST rechazarse con un error claro antes de consultar.

#### Scenario: Citas y bloqueos con su tipo
- **GIVEN** un mecánico con un bloqueo y una cita confirmada posterior, y una cita cancelada dentro del intervalo
- **WHEN** se consultan sus periodos ocupados
- **THEN** se obtienen el bloqueo, marcado como bloqueo, y la cita, marcada como cita, por orden de inicio y con zona horaria, y no la cancelada

#### Scenario: Instantes absolutos
- **GIVEN** un bloqueo guardado el 28 de marzo de 2027 de 01:30 a 03:30 hora de Madrid
- **WHEN** se consultan los periodos ocupados de ese día
- **THEN** el inicio y el fin devueltos representan los mismos instantes absolutos que se guardaron

#### Scenario: Intervalo vacío o invertido
- **WHEN** se consultan los periodos ocupados con un inicio igual o posterior al fin
- **THEN** se produce un error claro y no se consulta la base de datos

#### Scenario: Mecánico inexistente
- **WHEN** se consultan los periodos ocupados de un mecánico que no existe
- **THEN** se obtiene una lista vacía

### Requirement: Próximas citas de un cliente desde la aplicación
La aplicación SHALL obtener, de forma asíncrona, las próximas citas de un cliente con las mismas reglas que el requisito «Consulta de próximas citas de un cliente» de `database`, con el nombre del servicio y con la hora actual recibida como parámetro.

#### Scenario: Próximas citas con el nombre del servicio
- **GIVEN** un cliente con una cita pasada, una futura confirmada y una futura cancelada
- **WHEN** se consultan sus próximas citas
- **THEN** se obtiene solo la futura confirmada, con el nombre de su servicio y su periodo con zona horaria

#### Scenario: Cliente inexistente
- **WHEN** se consultan las próximas citas de un cliente que no existe
- **THEN** se obtiene una lista vacía

### Requirement: Horas sin zona en los repositorios
Cuando un repositorio recibe una hora sin zona horaria, MUST interpretarla como hora del taller (`Europe/Madrid`). Si esa hora no existe o es ambigua por un cambio de hora, MUST rechazarla con un error claro.

#### Scenario: Hora sin zona
- **WHEN** se consulta con la hora sin zona 10:00 del 3 de diciembre de 2026
- **THEN** se interpreta como las 10:00 de Madrid de ese día

#### Scenario: Hora inexistente
- **WHEN** se consulta con la hora sin zona 02:30 del 28 de marzo de 2027, que no existe porque los relojes saltan de 02:00 a 03:00
- **THEN** se produce un error claro

#### Scenario: Hora ambigua
- **WHEN** se consulta con la hora sin zona 02:30 del 31 de octubre de 2027, que ocurre dos veces
- **THEN** se produce un error claro

### Requirement: Semilla de datos sintéticos
La semilla SHALL crear el taller ficticio de un mecánico en León: horario de lunes a viernes de 9:00 a 14:00 y de 16:00 a 19:00 en hora de Madrid, el catálogo de servicios, veinte clientes con sus vehículos y unas treinta citas confirmadas en los 14 días naturales siguientes al día de la fecha de referencia, en días laborables, dentro del horario y en huecos libres. Los nombres MUST salir de una lista fija.

#### Scenario: Taller completo
- **WHEN** se ejecuta la semilla sobre una base migrada y vacía
- **THEN** existen un mecánico, su horario semanal, los 12 servicios del catálogo, 20 clientes con vehículos y entre 25 y 35 citas confirmadas en la ventana

#### Scenario: Citas en días y horas válidos
- **WHEN** se ejecuta la semilla
- **THEN** cada cita de la ventana cae en un día laborable que no es de cierre, dentro del horario del mecánico, empieza al día siguiente de la fecha de referencia o después, y no se solapa con otra

#### Scenario: Huecos ocupados por una cita real
- **GIVEN** una cita confirmada sin la marca de la semilla que ocupa un hueco de la ventana
- **WHEN** se ejecuta la semilla
- **THEN** termina sin errores, no modifica esa cita y no coloca ninguna cita sembrada en ese hueco

#### Scenario: Formatos de los datos
- **WHEN** se ejecuta la semilla
- **THEN** cada matrícula cumple la validación de matrículas del dominio, cada teléfono tiene un formato no válido como número real y cada chat de Telegram no es numérico

#### Scenario: Fecha de referencia fijada
- **WHEN** se ejecuta la semilla dos veces, sobre bases vacías, con la misma fecha de referencia
- **THEN** las dos bases contienen los mismos datos en todas las columnas, salvo los identificadores y la fecha de creación

### Requirement: Semilla repetible y regenerable
Ejecutar la semilla varias veces MUST NOT duplicar ninguna fila. Cada ejecución SHALL restablecer el horario semanal del mecánico y regenerar las citas y los bloqueos marcados como sembrados para la fecha de referencia, sin tocar ninguna fila sin esa marca.

#### Scenario: Ejecutar dos veces con la misma fecha
- **GIVEN** una base en la que ya se ha ejecutado la semilla
- **WHEN** se ejecuta otra vez con la misma fecha de referencia
- **THEN** el número de filas de cada tabla es el mismo y no hay errores

#### Scenario: Otra fecha de referencia
- **GIVEN** una base sembrada con una fecha de referencia
- **WHEN** se ejecuta con una fecha posterior
- **THEN** las citas sembradas anteriores se sustituyen por otras en la nueva ventana, sin errores de solape, y las filas sin la marca de la semilla no cambian

#### Scenario: Horario editado a mano
- **GIVEN** una base sembrada a la que se ha añadido a mano un tramo de horario del sábado
- **WHEN** se ejecuta la semilla
- **THEN** ese tramo desaparece y el horario vuelve a ser de lunes a viernes

### Requirement: Cierres del taller para cualquier año
La semilla SHALL registrar como cierres los festivos de Castilla y León, más los locales de León (24 de junio y 5 de octubre), de cada año que toca la ventana: el de la fecha de referencia y el del final de los 14 días. Los festivos autonómicos que caen en domingo se registran el lunes siguiente.

#### Scenario: Festivos nacionales en cualquier año
- **WHEN** se ejecuta la semilla con una fecha de referencia de un año en el que el 1 de enero y el 25 de diciembre no caen en domingo
- **THEN** los dos días son cierres, y también el 23 de abril si no cae en domingo

#### Scenario: Festivo en domingo
- **WHEN** se calculan los cierres de 2033, cuyo 25 de diciembre es domingo
- **THEN** el lunes 26 de diciembre es cierre

#### Scenario: Ventana que cruza de año
- **WHEN** se ejecuta la semilla con la fecha de referencia 24 de diciembre de 2026
- **THEN** el 1 de enero de 2027 es cierre

#### Scenario: Festivos locales de León
- **WHEN** se ejecuta la semilla
- **THEN** el 24 de junio y el 5 de octubre del año de la fecha de referencia son cierres

#### Scenario: Sin citas en cierres
- **GIVEN** una fecha de referencia cuya ventana incluye un festivo
- **WHEN** se ejecuta la semilla
- **THEN** no hay ninguna cita sembrada ese día

### Requirement: Casos de cambio de hora en la semilla
La semilla SHALL incluir, con fechas fijas que no dependen de la fecha de referencia, un bloqueo de agenda y una cita en cada cambio de hora de 2027 (28 de marzo y 31 de octubre) de Europe/Madrid, aunque caigan de madrugada y fuera del horario del taller.

#### Scenario: Cambio de hora de marzo
- **WHEN** se ejecuta la semilla
- **THEN** existe un bloqueo del 28 de marzo de 2027 de 01:30 a 03:30 hora de Madrid, que dura una hora real, y una cita de 03:30 a 04:30 que empieza donde termina el bloqueo

#### Scenario: Cambio de hora de octubre
- **WHEN** se ejecuta la semilla
- **THEN** existe un bloqueo del 31 de octubre de 2027 de 01:30 a 03:30 hora de Madrid, que dura tres horas reales, y una cita de 03:30 a 04:30 que empieza donde termina el bloqueo

### Requirement: Semilla solo en bases locales
La semilla MUST negarse a ejecutarse, con un error claro, si la base de datos de destino no es local (servidor `localhost`, `127.0.0.1` o `::1`), y el error MUST NOT mostrar la URL completa.

#### Scenario: Base local
- **WHEN** se ejecuta la semilla contra una base en `localhost`
- **THEN** se ejecuta

#### Scenario: Base no local
- **WHEN** se ejecuta la semilla contra una base en un servidor remoto
- **THEN** termina con un error claro sin cambiar nada y sin mostrar la contraseña

### Requirement: Tests solo en bases de pruebas
Los tests de integración deshacen las migraciones, así que MUST rechazar, antes de ejecutar nada, cualquier URL que no apunte a una base de pruebas en un servidor local.

#### Scenario: Base de desarrollo
- **WHEN** la URL de los tests apunta a la base local `tallerbot`
- **THEN** se rechaza antes de ejecutar nada

#### Scenario: Servidor remoto
- **WHEN** la URL de los tests apunta a una base `tallerbot_test` en un servidor remoto
- **THEN** se rechaza antes de ejecutar nada

### Requirement: Acceso de solo lectura para desarrollo
El entorno local SHALL ofrecer un rol de base de datos que solo puede leer, también después de deshacer y volver a aplicar las migraciones. Cualquier intento de insertar, modificar o borrar con ese rol MUST rechazarse por permisos de la base de datos.

#### Scenario: Lectura permitida
- **WHEN** el rol de solo lectura cuenta las citas confirmadas de mañana
- **THEN** la consulta devuelve el número

#### Scenario: Escritura rechazada por permisos
- **WHEN** el rol de solo lectura intenta borrar las citas canceladas
- **THEN** la base de datos lo rechaza con el error `42501` y no se borra nada

#### Scenario: Lectura tras volver a migrar
- **GIVEN** un rol de solo lectura configurado
- **WHEN** se deshacen y se vuelven a aplicar las migraciones
- **THEN** el rol sigue pudiendo leer las tablas
