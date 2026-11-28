# OpenSpec en TallerBot

Lee esta guía al crear, retomar, validar, sincronizar o archivar un cambio. Usa el comando o skill de OpenSpec de la fase en curso (`/opsx:propose`, `/clarificar`, `/opsx:apply`, `/cerrar-cambio`, `/opsx:archive`, tal como fija `CLAUDE.md`); esta guía recoge los detalles de fases, ficheros y deltas que comparten esas operaciones.

## Alcance y fases

El proyecto tiene un único OpenSpec: ejecútalo desde la raíz del repositorio y mantén su estado en `openspec/`. No hace falta resolver a qué servicio pertenece un cambio.

Invoca el comando de la fase en curso. Una propuesta está completa cuando existen todos los artefactos que su esquema exige antes de aplicar, algo que una sesión posterior puede completar (por ejemplo con `openspec-continue-change`, si lo tienes instalado). Cuando esté completa y validada, y antes de presentarla o, si las dos fases están autorizadas, antes de implementarla, ofrécele la [revisión adversaria](revision-adversaria.md#cuándo-se-ejecuta), la haya creado el comando o skill que sea (los skills originales de OpenSpec terminan en «lista para implementar» sin este paso); esa sección dice cómo recomendarla, cuándo no preguntar y cómo se presenta y se registra una revisión que no se ejecutó. Presenta una propuesta revisada con el informe de la revisión. Si la revisión no puede ejecutarse, dilo al presentarla y no revises tú mismo los artefactos en su lugar. Una propuesta revisada que cambie después de presentarse vuelve a pasar por la regla de rondas, y una cuya revisión no se ejecutó vuelve a ofrecerse si el cambio añade una señal que la justifique.

Presenta la propuesta completa para su revisión antes de implementar, salvo que el usuario haya autorizado explícitamente las dos fases. Retoma una fase existente a partir de sus artefactos en lugar de recrear el cambio. No deduzcas permiso para hacer commit, push, despliegue o publicación a partir de una lista de tareas completada.

## Artefactos y trabajo retomable

El esquema configurado determina los artefactos obligatorios. El esquema `spec-driven` instalado usa `proposal.md`, `design.md`, las specs delta por capacidad en `specs/` y `tasks.md`. Consulta `openspec status --change <nombre> --json` y `openspec instructions <artefacto> --change <nombre> --json` en lugar de suponer que otro esquema tiene la misma forma.

Ficheros como `progress.md` y `verification.md` son documentos de apoyo opcionales creados para una tarea; no son artefactos del esquema ni fases formales del flujo. Úsalos solo cuando un checkpoint breve o un registro de verificación facilite retomar un trabajo de varias sesiones (el registro de las rondas de revisión va en `verification.md`). La lista de tareas permanece en `tasks.md` con `- [ ]` y `- [x]`, sin estados de casilla personalizados; la marca `[yo]` o `[agente]` de cada tarea indica quién la hace y no es un estado. Deja las desviaciones sustanciales y la evidencia fuera de la prosa repetitiva de «tarea completada».

Que `openspec status` marque un artefacto como listo significa que existen los ficheros requeridos, no que las tareas de implementación, los tests o la integración estén completos. Antes de retomar, lee el checkpoint y las tareas actuales, las instrucciones aplicables y las secciones necesarias del diseño y las specs. Cuando el trabajo se entregue de forma incremental, separa lo completado en local, lo verificado y lo integrado.

Cada requisito tiene un test o un caso en `evals/`; indica cuál en la descripción del cambio y en la tarea que lo implementa.

## Editar las specs delta

- Haz coincidir cada delta con su spec principal real. Un comportamiento nuevo es `ADDED`; el cambio de un requisito existente es `MODIFIED`. Retirar un requisito existente necesita `REMOVED`, con su motivo y su migración. No inventes un requisito principal eliminado porque una instrucción parecida existiera en un skill o en una guía.
- Un bloque `MODIFIED` sustituye el requisito completo, incluidos sus escenarios. Parte del bloque real de la spec principal y aplica el cambio buscado; compara el resultado para que la copia no pierda escenarios no relacionados.
- Compara los nombres de `MODIFIED`, `REMOVED` y los de origen de un renombrado con las specs principales actuales, teniendo en cuenta las operaciones de renombrado de la misma delta. En OpenSpec 1.3.0 los renombrados se aplican antes que las eliminaciones, las modificaciones y las adiciones.
- En un bloque `RENAMED`, copia cada cabecera en sus líneas `FROM:` y `TO:` sin cambios, aunque contenga acentos graves; no los escapes con una barra invertida. En OpenSpec 1.11.0 se observó que la barra invertida pasa a formar parte del nombre: la validación estricta pasa, pero el archivado aborta con «source not found».
- En OpenSpec 1.3.0, actualizar el `## Purpose` de una capacidad existente exige editar directamente la spec principal; la aplicación de la delta conserva ese preámbulo. Las specs nuevas pueden recibir un Purpose provisional al archivar, que debes sustituir por una descripción exacta.
- Mantén los encabezados de escenario como `#### Scenario:` y los de requisito como `### Requirement:`. Usa `openspec validate <nombre> --strict`; el nombre del cambio es posicional en la validación, a diferencia del parámetro `--change` de status e instructions.

Estas observaciones por versión las registró otro proyecto: comprueba tu versión con `openspec --version` y verifica el comportamiento antes de darlas por válidas.

Revisa las specs principales relevantes al retirar un mecanismo, para que los requisitos antiguos no sigan describiéndolo como vigente. Un movimiento de documentación que no cambia ningún requisito no justifica reescribir una spec de comportamiento ajena.

## Identidad de los requisitos e idioma de las specs

Las specs se escriben en español, según `CLAUDE.md`. La cabecera `### Requirement:` es la identidad del requisito: el archivado encuentra un requisito `MODIFIED`, `REMOVED` o renombrado por el texto exacto de la cabecera en la spec principal. Una delta que modifica un requisito debe conservar su cabecera exacta, o el archivado falla o duplica el requisito; reformular una cabecera existente es un renombrado y se declara como tal con `RENAMED`.

Conserva en cada requisito las palabras clave normativas en inglés (SHALL, MUST, MUST NOT), que la validación estricta de OpenSpec espera encontrar en el texto, aunque el resto de la spec esté en español. Si cambias el idioma de una spec existente, no cambia ningún requisito: compara el número de `### Requirement:` y `#### Scenario:` con el original, ejecuta `openspec validate --specs --strict` y, cuando una traducción deje de coincidir con el código, registra la desviación en lugar de reescribirla en silencio. Los cambios archivados son evidencia histórica y conservan su idioma original.

## Validación y comprobaciones de archivado

La validación estricta de un cambio comprueba la forma de los artefactos y las deltas; no demuestra que cada delta se aplique a las specs principales actuales. Antes de archivar, compara los nombres de los requisitos afectados y revisa las specs reconstruidas previstas, incluidos los escenarios conservados y los cambios directos de Purpose. Mantén los requisitos reales de verificación y de entrega del cambio, y no archives trabajo sin terminar solo para que su directorio desaparezca.

OpenSpec 1.3.0 valida y aplica las actualizaciones de las specs principales antes de mover el cambio al archivo. Inspecciona después tanto las specs resultantes como los directorios de origen y destino del cambio. Algunos fallos vuelven sin un código de salida de error y no todos son atómicos: las specs principales pueden haber cambiado ya antes de un error posterior de validación o de movimiento de directorio. Un código de salida correcto del shell no es evidencia suficiente.

En Windows se observó un fallo `EBUSY` al mover el directorio, que dejó las specs principales actualizadas y el cambio aún en `changes/`. La implementación de archivado instalada reintentaba `EPERM`/`EXDEV` copiando y borrando, pero no `EBUSY`. No vuelvas a ejecutar a ciegas la aplicación de deltas: inspecciona primero el diff, confirma exactamente qué requisitos se aplicaron, busca cabeceras duplicadas y libera el bloqueo del fichero. Solo cuando cada actualización de spec prevista esté verificada como completa, la recuperación debe terminar únicamente el movimiento al directorio de archivo fechado correspondiente.

Retirar todos los requisitos de una capacidad requiere un tratamiento especial: la spec vacía resultante se rechaza. Revisa de forma explícita la eliminación prevista de esa capacidad principal y cualquier otra actualización de las deltas. `--skip-specs` omite todas las actualizaciones de specs del cambio, así que solo es adecuado cuando todas las actualizaciones o eliminaciones necesarias ya están aplicadas y verificadas; no es un atajo para una delta que falla. Conserva el motivo de la eliminación en las deltas archivadas del cambio.

Estos detalles de archivado se comprobaron contra OpenSpec 1.3.0 en septiembre de 2026 en otro proyecto. Compruébalos con tu versión y vuelve a hacerlo cuando una actualización de la CLI cambie el flujo.
