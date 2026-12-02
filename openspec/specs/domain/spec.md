# domain Specification

## Purpose

Define el vocabulario y las reglas del dominio de las reservas de TallerBot (listas cerradas de valores, orden de urgencias, catálogo de servicios, huecos de tiempo y mensajes) para que el resto de capas los use sin depender de infraestructura.

## Requirements

### Requirement: Canales cerrados
El sistema SHALL reconocer exactamente un canal de mensajería: `telegram`. Cualquier otro valor MUST rechazarse.

#### Scenario: Lista completa
- **WHEN** se enumeran los canales
- **THEN** el único canal es `telegram`

#### Scenario: Canal desconocido
- **WHEN** se construye un canal a partir del texto `telegarm`
- **THEN** se produce un error de validación

### Requirement: Tipos de mensaje cerrados
El sistema SHALL reconocer exactamente estos tipos de mensaje: `book_appointment`, `check_appointment`, `reschedule_appointment`, `cancel_appointment`, `technical_question`, `quote_request`, `vehicle_status`, `workshop_info`, `complaint`, `greeting` y `other`. Cualquier otro valor MUST rechazarse.

#### Scenario: Valor conocido
- **WHEN** se construye un tipo de mensaje a partir del texto `book_appointment`
- **THEN** se obtiene el tipo «pedir cita»

#### Scenario: Valor desconocido
- **WHEN** se construye un tipo de mensaje a partir del texto `book`
- **THEN** se produce un error de validación

#### Scenario: Lista completa
- **WHEN** se enumeran los tipos de mensaje
- **THEN** son exactamente los once valores indicados

### Requirement: Urgencias cerradas
El sistema SHALL reconocer exactamente estas urgencias: `low`, `medium`, `high` y `critical`. Cualquier otro valor MUST rechazarse.

#### Scenario: Lista completa
- **WHEN** se enumeran las urgencias
- **THEN** son exactamente `low`, `medium`, `high` y `critical`

#### Scenario: Valor desconocido
- **WHEN** se construye una urgencia a partir del texto `urgent`
- **THEN** se produce un error de validación

### Requirement: Tipos de servicio cerrados
El sistema SHALL reconocer exactamente estos tipos de servicio: `oil_change`, `maintenance`, `brakes`, `tyres`, `diagnosis`, `electrical`, `air_conditioning`, `spark_plugs`, `suspension`, `wheel_alignment`, `pre_itv` y `other`. Cualquier otro valor MUST rechazarse.

#### Scenario: Lista completa
- **WHEN** se enumeran los tipos de servicio
- **THEN** son exactamente los doce valores indicados

#### Scenario: Valor desconocido
- **WHEN** se construye un tipo de servicio a partir del texto `painting`
- **THEN** se produce un error de validación

### Requirement: Estados de cita cerrados
El sistema SHALL reconocer exactamente dos estados de cita: `confirmed` y `cancelled`. Cualquier otro valor MUST rechazarse.

#### Scenario: Lista completa
- **WHEN** se enumeran los estados de cita
- **THEN** son exactamente `confirmed` y `cancelled`

#### Scenario: Estado de una fase posterior
- **WHEN** se construye un estado de cita a partir del texto `completed`
- **THEN** se produce un error de validación

### Requirement: Valores tolerantes a mayúsculas y espacios
Al construir un valor de cualquier lista cerrada a partir de un texto, el sistema SHALL ignorar las mayúsculas y los espacios en blanco al principio y al final, de modo que `" HIGH "` equivale a `high`.

#### Scenario: Mayúsculas
- **WHEN** se construye una urgencia a partir del texto `HIGH`
- **THEN** se obtiene la urgencia alta

#### Scenario: Espacios en los extremos
- **WHEN** se construye un tipo de servicio a partir del texto ` brakes `
- **THEN** se obtiene el servicio de frenos

#### Scenario: Dentro de un modelo
- **WHEN** se crea una clasificación con la urgencia `High`
- **THEN** la clasificación se crea con la urgencia alta

### Requirement: Valores legibles como texto
Cada valor de las listas cerradas SHALL representarse y serializarse como su texto en minúsculas (por ejemplo, `high`), y MUST ser igual a ese texto al compararlo.

#### Scenario: Igualdad con el texto
- **WHEN** se compara la urgencia alta con el texto `high`
- **THEN** son iguales

#### Scenario: Serialización a JSON
- **WHEN** se serializa a JSON un objeto del dominio que contiene la urgencia alta
- **THEN** el JSON contiene el texto `"high"`

### Requirement: Orden de las urgencias
El sistema SHALL ordenar las urgencias de menor a mayor como `low < medium < high < critical`, con independencia del orden alfabético de sus textos. Toda urgencia MUST tener una posición en ese orden.

#### Scenario: Orden independiente del alfabeto
- **WHEN** se compara la posición de `high` con la de `low`
- **THEN** `high` está por encima de `low`, aunque `"high" < "low"` alfabéticamente

#### Scenario: Orden completo
- **WHEN** se ordenan todas las urgencias por su posición
- **THEN** el resultado es `low`, `medium`, `high`, `critical`

#### Scenario: Ninguna urgencia sin posición
- **WHEN** se comprueba cada urgencia existente
- **THEN** todas tienen una posición definida

### Requirement: Urgencia más alta de dos
El sistema SHALL devolver, dadas dos urgencias, la que tiene mayor posición en el orden de urgencias. El resultado MUST no depender del orden en que se pasen.

#### Scenario: La más alta gana en cualquier orden
- **WHEN** se pide la más alta entre `high` y `critical`, y también entre `critical` y `high`
- **THEN** el resultado es `critical` en los dos casos

#### Scenario: Caso que falla con el orden alfabético
- **WHEN** se pide la más alta entre `low` y `medium`
- **THEN** el resultado es `medium`

#### Scenario: Urgencias iguales
- **WHEN** se pide la más alta entre `medium` y `medium`
- **THEN** el resultado es `medium`

#### Scenario: Todas las combinaciones
- **WHEN** se pide la más alta para cada uno de los 16 pares posibles de urgencias
- **THEN** cada resultado es la urgencia de mayor posición del par

### Requirement: Catálogo de servicios completo
El sistema SHALL tener una entrada de catálogo para cada tipo de servicio, con su nombre en español. Todos los servicios, salvo `other`, SHALL tener una duración estimada fija. `other` agrupa los trabajos que no están en el catálogo: no tiene duración y la decide el mecánico al proponer la cita.

#### Scenario: Ningún servicio sin entrada
- **WHEN** se busca en el catálogo cada tipo de servicio existente
- **THEN** todos tienen una entrada con nombre

#### Scenario: Solo «otros» sin duración
- **WHEN** se buscan las entradas del catálogo sin duración
- **THEN** la única es la de `other`

#### Scenario: Valores de referencia
- **WHEN** se compara cada entrada del catálogo con la tabla de referencia
- **THEN** coinciden el nombre y la duración: `oil_change` «Cambio de aceite y filtro» 60 min, `maintenance` «Revisión periódica» 120, `brakes` «Frenos» 90, `tyres` «Neumáticos» 60, `diagnosis` «Diagnóstico» 60, `electrical` «Electricidad y batería» 90, `air_conditioning` «Aire acondicionado» 60, `spark_plugs` «Bujías y encendido» 60, `suspension` «Suspensión y amortiguadores» 120, `wheel_alignment` «Alineación y equilibrado» 60, `pre_itv` «Revisión previa a la ITV» 60 y `other` «Otros» sin duración

#### Scenario: Ejemplo
- **WHEN** se consulta la entrada de `brakes`
- **THEN** su nombre es «Frenos» y su duración es de 90 minutos

#### Scenario: Otros sin duración
- **WHEN** se consulta la entrada de `other`
- **THEN** su nombre es «Otros» y no tiene duración

### Requirement: Duración válida de un servicio
Cuando una entrada del catálogo tiene duración, esta MUST ser mayor que cero y múltiplo de 30 minutos, y una entrada que no lo cumpla MUST rechazarse. Una entrada MAY no tener duración, que es el caso de `other`.

#### Scenario: Duración que no es múltiplo de 30
- **WHEN** se crea una entrada de catálogo con una duración de 45 minutos
- **THEN** se produce un error de validación

#### Scenario: Duración cero
- **WHEN** se crea una entrada de catálogo con una duración de 0 minutos
- **THEN** se produce un error de validación

#### Scenario: Entrada sin duración
- **WHEN** se crea una entrada de catálogo con nombre y sin duración
- **THEN** se crea correctamente y su duración queda vacía

### Requirement: Hueco con hora de inicio y duración
Un hueco de tiempo SHALL tener una hora de inicio con zona horaria y una duración estimada mayor que cero. Un inicio sin zona horaria o una duración cero o negativa MUST rechazarse.

#### Scenario: Hueco válido
- **WHEN** se crea un hueco que empieza a las 9:00 en Europe/Madrid con una duración de 90 minutos
- **THEN** el hueco se crea correctamente

#### Scenario: Inicio sin zona
- **WHEN** se crea un hueco cuyo inicio no tiene zona horaria
- **THEN** se produce un error de validación

#### Scenario: Duración cero
- **WHEN** se crea un hueco con una duración de 0 minutos
- **THEN** se produce un error de validación

#### Scenario: Duración negativa
- **WHEN** se crea un hueco con una duración de menos 30 minutos
- **THEN** se produce un error de validación

### Requirement: Fin estimado del hueco
El sistema SHALL calcular el fin estimado de un hueco sumando su duración real a su inicio, también cuando el hueco cruza un cambio de hora, y MUST devolverlo en la misma zona horaria del inicio.

#### Scenario: Fin en un día normal
- **WHEN** se pide el fin de un hueco que empieza a las 9:00 en Europe/Madrid y dura 90 minutos
- **THEN** el fin es las 10:30 en Europe/Madrid

#### Scenario: Cambio de hora de octubre
- **WHEN** se pide el fin de un hueco que empieza a las 1:30 del 25 de octubre de 2026 en Europe/Madrid y dura 3 horas
- **THEN** el fin es las 3:30 de ese día en Europe/Madrid, porque la hora de 2:00 a 3:00 se repite

#### Scenario: Cambio de hora de marzo
- **WHEN** se pide el fin de un hueco que empieza a las 1:30 del 28 de marzo de 2027 en Europe/Madrid y dura 1 hora
- **THEN** el fin es las 3:30 de ese día en Europe/Madrid, porque la hora de 2:00 a 3:00 no existe

### Requirement: Hueco inmutable e igualdad por instantes
Un hueco SHALL ser inmutable una vez creado. Dos huecos MUST considerarse iguales si empiezan en el mismo instante y duran lo mismo, aunque sus inicios estén escritos en zonas horarias distintas, y poder usarse como elemento de un conjunto.

#### Scenario: Modificar un hueco
- **WHEN** se intenta cambiar la duración de un hueco ya creado
- **THEN** se produce un error y el hueco no cambia

#### Scenario: Mismo instante en zonas distintas
- **WHEN** se comparan un hueco de 60 minutos que empieza a las 9:00 en Europe/Madrid y otro de 60 minutos que empieza a las 8:00 UTC, en una fecha de invierno
- **THEN** son iguales

#### Scenario: Conjunto
- **WHEN** se añaden a un conjunto esos dos huecos iguales
- **THEN** el conjunto tiene un solo elemento

#### Scenario: Misma hora, distinta duración
- **WHEN** se comparan dos huecos que empiezan a la misma hora pero duran 60 y 90 minutos
- **THEN** no son iguales

### Requirement: Solape de huecos semiabiertos
Un hueco SHALL incluir su inicio y excluir su fin. Dos huecos MUST considerarse solapados si y solo si comparten algún instante real, comparando instantes absolutos aunque estén en zonas horarias distintas o cruzando un cambio de hora.

#### Scenario: Huecos contiguos
- **WHEN** se comparan un hueco de 60 minutos que empieza a las 9:00 y otro de 60 minutos que empieza a las 10:00, ambos en Europe/Madrid
- **THEN** no se solapan

#### Scenario: Solape parcial
- **WHEN** se comparan un hueco de 60 minutos a las 9:00 y otro de 60 minutos a las 9:30, ambos en Europe/Madrid
- **THEN** se solapan, en cualquier orden de comparación

#### Scenario: Un hueco dentro de otro
- **WHEN** se comparan un hueco de 180 minutos a las 9:00 y otro de 60 minutos a las 10:00, ambos en Europe/Madrid
- **THEN** se solapan, en cualquier orden de comparación

#### Scenario: Huecos separados
- **WHEN** se comparan un hueco de 60 minutos a las 9:00 y otro de 60 minutos a las 11:00, ambos en Europe/Madrid
- **THEN** no se solapan

#### Scenario: Zonas horarias distintas
- **WHEN** se comparan un hueco de 60 minutos a las 9:00 en Europe/Madrid y otro de 60 minutos a las 7:30 UTC, en una fecha de invierno
- **THEN** se solapan, porque el segundo empieza a las 8:30 hora de Madrid

#### Scenario: Cambio de hora
- **WHEN** se comparan un hueco de 3 horas que empieza a la 1:30 del 25 de octubre de 2026 en Europe/Madrid y otro de 60 minutos que empieza a las 4:00 de ese día en Europe/Madrid
- **THEN** no se solapan, porque el primero termina a las 3:30 reales y no a las 4:30 que daría contar el reloj

### Requirement: Texto de un mensaje entrante
El texto de un mensaje entrante SHALL guardarse sin espacios en blanco (espacios, saltos de línea y tabuladores) al principio ni al final, y MUST tener entre 1 y 2000 caracteres después de quitarlos, contados como caracteres de Python.

#### Scenario: Espacios en los extremos
- **WHEN** llega un mensaje con el texto `"  Hola \n"`
- **THEN** su texto queda como `"Hola"`

#### Scenario: Solo espacios en blanco
- **WHEN** llega un mensaje cuyo texto solo tiene espacios y saltos de línea
- **THEN** se produce un error de validación

#### Scenario: Texto en el límite
- **WHEN** llega un mensaje con exactamente 2000 caracteres
- **THEN** se acepta

#### Scenario: Texto demasiado largo
- **WHEN** llega un mensaje con 2001 caracteres después de quitar los espacios de los extremos
- **THEN** se produce un error de validación

### Requirement: Mensaje entrante independiente del canal
Un mensaje entrante SHALL contener el canal, el identificador del chat y el identificador externo del mensaje (ambos como texto no vacío tras quitar espacios), el texto, el nombre del remitente (opcional) y el momento de recepción con zona horaria, sin ningún dato propio de un canal concreto. Un momento de recepción sin zona MUST rechazarse.

#### Scenario: Mensaje completo
- **WHEN** se crea un mensaje entrante con todos sus campos y un momento de recepción con zona
- **THEN** el mensaje se crea correctamente

#### Scenario: Sin nombre de remitente
- **WHEN** se crea un mensaje entrante sin nombre de remitente, o con uno que solo tiene espacios
- **THEN** el mensaje se crea correctamente y el nombre queda vacío

#### Scenario: Identificador de chat vacío
- **WHEN** se crea un mensaje entrante con el identificador de chat vacío
- **THEN** se produce un error de validación

#### Scenario: Identificador externo vacío
- **WHEN** se crea un mensaje entrante con el identificador externo vacío
- **THEN** se produce un error de validación

#### Scenario: Canal desconocido
- **WHEN** se crea un mensaje entrante con el canal `telegarm`
- **THEN** se produce un error de validación

#### Scenario: Recepción sin zona
- **WHEN** se crea un mensaje entrante con un momento de recepción sin zona horaria
- **THEN** se produce un error de validación

### Requirement: Pulsación de botón
Una pulsación de botón SHALL contener el canal, el identificador del chat, el identificador externo, el dato del botón y el momento de recepción con zona horaria. Los identificadores y el dato del botón se guardan sin espacios en los extremos y MUST NOT quedar vacíos. Un momento de recepción sin zona MUST rechazarse.

#### Scenario: Pulsación válida
- **WHEN** se crea una pulsación con todos sus campos y un momento con zona
- **THEN** la pulsación se crea correctamente

#### Scenario: Dato vacío
- **WHEN** se crea una pulsación con un dato de botón vacío o que solo tiene espacios
- **THEN** se produce un error de validación

#### Scenario: Identificador de chat vacío
- **WHEN** se crea una pulsación con el identificador de chat vacío
- **THEN** se produce un error de validación

#### Scenario: Recepción sin zona
- **WHEN** se crea una pulsación con un momento de recepción sin zona horaria
- **THEN** se produce un error de validación

### Requirement: Campos obligatorios de la clasificación
La clasificación de un mensaje SHALL tener siempre tipo de mensaje, urgencia y resumen. El resumen MUST guardarse sin espacios en blanco en los extremos y tener entre 1 y 200 caracteres. El resto de campos (servicio, matrícula, descripción del vehículo, día preferido y hora preferida) SHALL ser opcionales, salvo lo que indica el requisito del servicio.

#### Scenario: Clasificación mínima
- **WHEN** se crea una clasificación de un saludo con tipo, urgencia y resumen
- **THEN** se crea correctamente y los campos opcionales quedan vacíos

#### Scenario: Sin resumen
- **WHEN** se crea una clasificación sin resumen
- **THEN** se produce un error de validación

#### Scenario: Resumen en el límite
- **WHEN** se crea una clasificación con un resumen de exactamente 200 caracteres
- **THEN** se crea correctamente

#### Scenario: Resumen demasiado largo
- **WHEN** se crea una clasificación con un resumen de 201 caracteres
- **THEN** se produce un error de validación

#### Scenario: Tipo de mensaje inventado
- **WHEN** se crea una clasificación con el tipo de mensaje `book`
- **THEN** se produce un error de validación

### Requirement: Servicio obligatorio al pedir una cita
Cuando el tipo de mensaje sea `book_appointment`, la clasificación MUST incluir el tipo de servicio. Para cualquier otro tipo, incluido `reschedule_appointment`, el servicio SHALL ser opcional.

#### Scenario: Pedir cita sin servicio
- **WHEN** se crea una clasificación de tipo `book_appointment` sin tipo de servicio
- **THEN** se produce un error de validación

#### Scenario: Pedir cita con servicio
- **WHEN** se crea una clasificación de tipo `book_appointment` con el servicio `brakes`
- **THEN** se crea correctamente

#### Scenario: Mover cita sin servicio
- **WHEN** se crea una clasificación de tipo `reschedule_appointment` sin tipo de servicio
- **THEN** se crea correctamente

#### Scenario: Queja sin servicio
- **WHEN** se crea una clasificación de tipo `complaint` sin tipo de servicio
- **THEN** se crea correctamente

### Requirement: Campos de texto opcionales vacíos
Cuando la matrícula, la descripción del vehículo o el nombre del remitente lleguen como cadena vacía o solo con espacios, el sistema SHALL tratarlos como «sin valor» y no como un error. La descripción del vehículo MUST tener como máximo 200 caracteres tras quitar los espacios de los extremos.

#### Scenario: Cadena vacía
- **WHEN** se crea una clasificación con la matrícula `""` y la descripción del vehículo `"   "`
- **THEN** se crea correctamente y ambos campos quedan sin valor

#### Scenario: Descripción en el límite
- **WHEN** se crea una clasificación con una descripción del vehículo de exactamente 200 caracteres
- **THEN** se crea correctamente

#### Scenario: Descripción demasiado larga
- **WHEN** se crea una clasificación con una descripción del vehículo de 201 caracteres
- **THEN** se produce un error de validación

### Requirement: Día y hora preferidos
La clasificación SHALL poder incluir un día preferido (una fecha de calendario) y una hora preferida (hora local del taller, sin zona), independientes entre sí. El sistema MUST aceptar cualquier día, pasado o futuro, y no exigir que haya día cuando hay hora ni al contrario. Una hora preferida con zona horaria MUST rechazarse: se interpreta siempre en la zona del taller (Europe/Madrid).

#### Scenario: Solo el día
- **WHEN** se crea una clasificación con un día preferido y sin hora preferida
- **THEN** se crea correctamente

#### Scenario: Solo la hora
- **WHEN** se crea una clasificación con una hora preferida y sin día preferido
- **THEN** se crea correctamente

#### Scenario: Día y hora
- **WHEN** se crea una clasificación con el día 2026-12-03 y la hora 10:00
- **THEN** se crea correctamente con ambos valores

#### Scenario: Día pasado
- **WHEN** se crea una clasificación con un día preferido anterior a hoy
- **THEN** se crea correctamente, porque el dominio no consulta el reloj

#### Scenario: Hora con zona
- **WHEN** se crea una clasificación con la hora preferida `10:00+01:00`
- **THEN** se produce un error de validación

### Requirement: Matrícula normalizada y validada
Una matrícula SHALL guardarse en mayúsculas y sin ningún carácter que no sea alfanumérico (ni en los extremos ni en medio), y MUST tener el formato actual español: cuatro cifras seguidas de tres consonantes, sin vocales, sin Ñ y sin Q. Una matrícula que no lo cumpla tras normalizarla MUST rechazarse.

#### Scenario: Guion
- **WHEN** se crea una clasificación con la matrícula `1234-bcd`
- **THEN** la matrícula queda como `1234BCD`

#### Scenario: Espacios y otros separadores
- **WHEN** se crea una clasificación con la matrícula ` 1234.b c_d! `
- **THEN** la matrícula queda como `1234BCD`

#### Scenario: Formato incorrecto
- **WHEN** se crea una clasificación con la matrícula `12AB`
- **THEN** se produce un error de validación

#### Scenario: Letras no permitidas
- **WHEN** se crea una clasificación con la matrícula `1234ABC`, `1234BÑC` o `1234BQC`
- **THEN** se produce un error de validación en los tres casos

#### Scenario: Solo separadores
- **WHEN** se crea una clasificación con la matrícula `---`
- **THEN** se crea correctamente y la matrícula queda sin valor

### Requirement: Modelos de datos inmutables
Los mensajes entrantes, las pulsaciones de botón y las clasificaciones SHALL ser inmutables una vez creados: cualquier intento de modificar uno de sus campos MUST producir un error y dejar el objeto sin cambios.

#### Scenario: Mensaje entrante
- **WHEN** se intenta cambiar el texto de un mensaje entrante ya creado
- **THEN** se produce un error y el texto no cambia

#### Scenario: Pulsación de botón
- **WHEN** se intenta cambiar el dato de una pulsación ya creada
- **THEN** se produce un error y el dato no cambia

#### Scenario: Clasificación
- **WHEN** se intenta cambiar el resumen de una clasificación ya creada
- **THEN** se produce un error y el resumen no cambia

### Requirement: Tablas de referencia de solo lectura
El catálogo de servicios y el orden de las urgencias SHALL ser de solo lectura: ninguna de sus entradas puede añadirse, cambiarse ni quitarse en tiempo de ejecución.

#### Scenario: Catálogo
- **WHEN** se intenta asignar una entrada nueva al catálogo de servicios
- **THEN** se produce un error y el catálogo no cambia

#### Scenario: Orden de urgencias
- **WHEN** se intenta cambiar la posición de una urgencia
- **THEN** se produce un error y la posición no cambia

### Requirement: Nombre de servicio no vacío
El nombre de una entrada del catálogo MUST tener al menos un carácter.

#### Scenario: Nombre vacío
- **WHEN** se crea una entrada de catálogo con el nombre vacío
- **THEN** se produce un error de validación

### Requirement: Esquema de la clasificación documentado
El esquema JSON de la clasificación SHALL incluir una descripción para cada campo, de modo que un modelo que lo reciba sepa qué poner en cada uno.

#### Scenario: Todos los campos descritos
- **WHEN** se genera el esquema JSON de la clasificación
- **THEN** cada uno de sus campos tiene una descripción no vacía

### Requirement: Dominio sin infraestructura
Los ficheros del paquete del dominio MUST importar únicamente la biblioteca estándar de Python, Pydantic y el propio dominio, y MUST NOT depender de la base de datos, el framework web, los canales de mensajería ni el proveedor del modelo.

#### Scenario: Importaciones permitidas
- **WHEN** se leen las importaciones de todos los ficheros del dominio
- **THEN** cada una pertenece a la biblioteca estándar, a Pydantic o al propio dominio

#### Scenario: Una importación ajena se detecta
- **WHEN** se analiza un fichero de ejemplo que importa `sqlalchemy`
- **THEN** la comprobación lo marca como no permitido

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
