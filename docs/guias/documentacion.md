# Documentación y contexto del agente

Usa esta convención al crear o revisar documentación, al cambiar las instrucciones del agente o al decidir dónde va un conocimiento nuevo. La documentación describe el sistema tal como está en el repositorio; el estado de lo desplegado necesita evidencia aparte.

## Propiedad de la información

| Lugar | Qué va aquí |
| --- | --- |
| `CLAUDE.md` | Visión breve del proyecto, restricciones esenciales (arquitectura no negociable), comandos, forma de trabajo y unos pocos disparadores de lectura |
| `AGENTS.md`, si existe | Un puntero de una o dos líneas a `CLAUDE.md`; sin instrucciones mantenidas por separado |
| `README.md` | Introducción para personas y arranque rápido, con un enlace a las guías |
| `docs/README.md`, cuando haya varias guías | Índice completo de las guías mantenidas, organizado por tarea y por responsabilidad de cada guía |
| `docs/guias/` | Guías técnicas vigentes (arquitectura, contratos, desarrollo, despliegue, operación) y las guías de fase del plan de aprendizaje |
| `docs/guias/plan-tallerbot.pdf` | El plan de aprendizaje y sus fases; no es una fuente técnica del sistema |
| `docs/decisiones.md` | Decisiones con consecuencias, con su motivo breve, su fecha y las condiciones para reconsiderarlas |
| OpenSpec | Requisitos vigentes en las specs principales; propuesta, diseño y tareas en el cambio correspondiente |
| Cambio activo o checkpoint de sesión | Trabajo sin terminar, hallazgos provisionales y la siguiente acción para retomar |
| Memoria personal | Preferencias y contexto personal sin terminar, con punteros a las fuentes del repositorio cuando existan |

Cada explicación técnica tiene un único propietario mantenido. Los enlaces, la orientación breve y las advertencias causales locales pueden remitir a él sin duplicar sus tablas ni su explicación completa. Prefiere un enlace al código o una referencia derivada para datos como los valores por defecto de un modelo o los campos de un esquema, que de otro modo exigirían copias sincronizadas a mano.

El conocimiento del proyecto tiene que estar en el repositorio: quien lo lea (tú dentro de unos meses, otra persona o un revisor del portfolio) no tiene tu memoria personal. No exijas acceso a una memoria privada, no copies ficheros personales al repositorio ni pongas rutas privadas en instrucciones compartidas. Cuando una tarea incluya revisar la memoria, verifica con la evidencia actual los datos del proyecto antes de promoverlos: una memoria antigua es una pista, no una autoridad.

## Orientación de una sesión nueva y disparadores de lectura

Un agente nuevo necesita orientación suficiente para elegir qué leer después. `CLAUDE.md` debe decir para qué sirve el proyecto, cuál es el camino principal de ejecución, dónde empieza el trabajo, cómo ejecutar las comprobaciones y qué restricciones podrían pasar desapercibidas. Incluye los invariantes transversales antes de remitir a su detalle: un agente no puede seguir un enlace para un riesgo que no sabe reconocer.

Después de la orientación, sigue las rutas de la tarea en curso. Usa el índice de `docs/` cuando no haya una ruta directa. Lee las secciones pertinentes y amplía según lo exijan las dependencias. El trabajo retomado también lee el cambio activo o el checkpoint. Empezar una sesión no obliga a leer todas las guías, y no se vuelven a leer instrucciones sin cambios que ya están en el contexto.

Escribe las entradas de navegación con una condición concreta, un destino y la materia que posee. Por ejemplo, «Cambiar los reintentos del webhook de Telegram → guía de operación, secciones de entrega y reenvío» dice cuándo y por qué seguirla; «lee primero la arquitectura» no marca ningún límite de tarea. Usa enlaces a ficheros reales y anclas estables.

Usa enlaces Markdown normales para la lectura condicional. Los imports con `@` de Claude cargan el contenido importado y no reducen el contexto de arranque.

## Elegir guías

Conserva los nombres de fichero y la propiedad que ya funcionan. Añade o divide una guía cuando el tema tenga material distinto suficiente o un disparador de lectura diferente que justifique la división. Consolida las guías que describen repetidamente el mismo flujo. No impongas ficheros de arquitectura, recorrido, operación y desarrollo ni crees secciones vacías para rellenar una plantilla.

Elige el conjunto más pequeño de guías que conserve el conocimiento útil y la navegación por tareas. Antes de añadir un fichero, comprueba si una sección existente puede ser su propietaria. Prefiere enlaces a la configuración autorizada y a símbolos del código con nombre antes que copiar valores por defecto, inventarios o números de línea que cambian a menudo. Incluye una instantánea solo cuando el lector la necesite, indicando su fuente y su fecha de verificación.

La arquitectura describe responsabilidades, límites y el modelo importante de ejecución y de datos. Una guía de operación posee el diagnóstico, la recuperación y el reenvío; una de desarrollo, la puesta en marcha local y las pruebas no triviales; una de contratos, lo que necesitan los consumidores (Telegram, la interfaz del proveedor de LLM). Un proyecto pequeño puede explicar su visión general en el README y mantener una sola guía sustantiva.

## Revisar y mantener la documentación

Una revisión completa abarca todo el material mantenido: `CLAUDE.md`, `AGENTS.md`, el README, las guías, las instrucciones de desarrollo y despliegue, `docs/decisiones.md`, los comentarios y docstrings del código y las referencias al cambio activo. Lee los documentos existentes y el código necesario para verificarlos. Revisa los comentarios en busca de afirmaciones obsoletas, explicaciones repetidas y procedimientos o historia que corresponden mejor a una guía; conserva los contratos locales útiles y el razonamiento causal. Anota qué se queda, qué se mueve, qué necesita reescribirse de fondo, qué pasa a ser histórico y qué se retira.

Los prompts, los fixtures y los datos de `evals/` son entradas de la aplicación aunque usen Markdown o JSON: localízalos para entender los límites, pero no los reescribas dentro de una limpieza de documentación. Los cambios OpenSpec archivados conservan la historia: corrige las referencias vigentes a ellos y distingue el comportamiento superado sin reescribir la evidencia histórica para que parezca actual.

Antes de mover o eliminar contenido, verifica los datos y las razones únicas contra el código, la configuración, los tests o evidencia operativa fechada. Resuelve las afirmaciones en conflicto en lugar de quedarte con el documento más corto. Distingue un valor por defecto del repositorio de un valor efectivo desplegado, una observación fechada de una regla universal de la plataforma, y una investigación abierta de una funcionalidad implementada.

Para un cambio de comportamiento acotado, actualiza el propietario relevante y sus referencias; una edición estrecha de una guía no obliga a releer todo el proyecto. Cuando cambie un flujo, comprueba los contratos y las rutas vecinas que dependen de él. Conserva los comandos útiles, pero verifica su directorio de trabajo, sus requisitos previos y la ubicación real de los tests; documenta las limitaciones en lugar de inventar una comprobación.

Tras mover algo, actualiza los enlaces entrantes mantenidos, el índice de guías y los disparadores de instrucciones afectados. Antes de sustituir un `AGENTS.md` duplicado, compáralo con `CLAUDE.md`, verifica su contenido único y consérvalo en el propietario adecuado.

Antes de dar una implementación por completa, compara el comportamiento final con cada propietario de documentación afectado y corrige en el mismo cambio sus referencias dependientes. Elimina o matiza las afirmaciones obsoletas, incluidas las que dicen que una funcionalidad ya conectada sigue sin conectar o pendiente de una fase posterior. Revisa también las guías existentes, no solo el texto nuevo: añadir lo último a `CLAUDE.md` y dejar sin cambios una guía antigua de arquitectura u operación no completa el mantenimiento. Limita esta pasada al comportamiento cambiado y a sus dependencias. Si una afirmación relevante no se puede verificar, señala esa incertidumbre concreta en lugar de dejarla como un hecho vigente.

Prefiere eliminar la duplicación o derivar los datos volátiles de su fuente. Cuando una comprobación existente detecta una incoherencia real, conserva esa protección si su documento se mueve. No añadas tests frágiles que solo comparen una redacción preferida o el recuento exacto de palabras de un fichero. Comprueba rutas y anclas reales y usa una navegación por tareas representativas para detectar rutas válidas pero difíciles de encontrar.

## Escritura y formato

Sigue las reglas de idioma de `CLAUDE.md`: el código, los identificadores y los commits van en inglés, y las specs y la documentación interna en español. Los comentarios y docstrings siguen al código. Los textos para el cliente son contenido de la aplicación y se escriben en español.

Los prompts, los textos para el cliente y los datos de evals no son documentación: cambiar un prompt cambia lo que hace el modelo, así que es un cambio en sí mismo cuyas comprobaciones (evals) se repiten, nunca un efecto secundario de editar documentación. Conserva el texto de la aplicación citado y la evidencia histórica en su idioma original.

Revisa el significado y la propiedad antes de reescribir: decide qué conservar, corregir, acortar, eliminar o mover a una guía existente. Escribe párrafos claros y explica las razones útiles sin narrar la sesión de edición. La concisión no tiene una cuota universal de líneas o tokens: deja la explicación necesaria para un uso correcto y omite la repetición. Al evaluar cambios de contexto, mide el coste completo de terminar tareas: tamaño de las instrucciones, lecturas extra, corrección, restricciones omitidas, tiempo y esfuerzo de corrección humana.

## Comentarios y docstrings

Mantén los comentarios junto al código cuando expliquen restricciones no evidentes, razones, modos de fallo o comportamiento algorítmico. Enuncia directamente el hecho causal útil. No repitas la sintaxis evidente ni dejes un historial de ediciones en mitad de una función o de un comando de despliegue. Lleva la investigación extensa y la historia operativa a su guía propietaria o a `docs/decisiones.md`, con una advertencia local breve o un enlace cuando ayude.

Usa docstrings breves, en estilo Google, en las interfaces públicas y en el comportamiento no trivial o poco claro: describen el contrato, los efectos secundarios y las excepciones relevantes, sin repetir la firma ni documentar mecánicamente cada función trivial. Comprueba si algún docstring lo consume la generación de esquemas o de documentación (por ejemplo, la descripción de los endpoints en la documentación OpenAPI de FastAPI) y verifica esa interfaz cuando cambie.

## Decisiones y trabajo sin terminar

Registra las decisiones de forma concisa en `docs/decisiones.md`: qué se eligió, por qué, la fecha y qué justificaría reconsiderarlo. En especial, anota la razón de cada valor de configuración o de prompt elegido o cambiado, para que quien mantenga el proyecto entienda su base. Los valores relacionados que dependen de la misma decisión pueden compartir entrada; actualiza la entrada existente en lugar de duplicarla. Enlaza a un diseño más largo para el argumento detallado. Un cambio de formato no es una decisión nueva. Marca con claridad las decisiones superadas y remite el comportamiento vigente a la guía que lo posee.

Mantén el estado temporal de una tarea en el cambio activo o en un checkpoint establecido, no en instrucciones permanentes de arranque. Un checkpoint identifica el alcance o la revisión, la operación inacabada, el estado de verificación y la siguiente acción. Actualízalo antes de un reinicio o un traspaso, sin acumular un diario de sesiones. Los ficheros opcionales de progreso o de evidencia son documentos de apoyo y no crean otra fase en el flujo de OpenSpec.
