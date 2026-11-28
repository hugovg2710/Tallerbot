# Revisión adversaria por un subagente de contexto limpio

Lee esta guía cuando un flujo o un comando pida una revisión adversaria de un trabajo terminado: una propuesta OpenSpec antes de implementarla (entre `/opsx:propose` o `/clarificar` y `/opsx:apply`) o el trabajo de una rama antes de abrir la PR o de `/cerrar-cambio`. La sesión que ha escrito o leído el trabajo no lo revisa sola: lanza un revisor separado y después comprueba lo que devuelve. Para una única decisión en curso no hace falta esta guía; sirve para el conjunto ya terminado.

## Cuándo se ejecuta

La revisión previa a la PR, siempre que el flujo la pida, lanza su revisor sin preguntar. La revisión de una propuesta solo se lanza si el desarrollador (la persona para la que trabaja la sesión) está de acuerdo. Antes de preguntar, comprueba que el cliente puede lanzar un subagente; si no puede, sigue **No disponible** en Límites. Después pregunta, con una recomendación razonada según el riesgo y la complejidad del cambio:

- Recomienda la revisión cuando el cambio altere el esquema de la base de datos, una migración de Alembic o un paso de despliegue, los secretos o los chats autorizados, un contrato externo (webhook de Telegram, interfaz del proveedor de LLM), la lógica de agenda y reservas (restricción de exclusión, idempotencia, ofertas vigentes), las reglas deterministas de urgencia o peligro, el prompt o la clasificación del LLM, o descanse en varias decisiones de diseño que dependen unas de otras.
- Recomienda saltarla para un cambio acotado que los tests y la revisión previa a la PR ya cubrirán: documentación, un valor de configuración que no abre ningún camino de código nuevo, un bug con su test de regresión o un único requisito sencillo.
- Si el cambio encaja en ninguna de las dos listas o en ambas, recomienda la revisión e indica qué señal ha decidido.

Una revisión cuesta una ejecución de un modelo potente que vuelve a leer las instrucciones, la petición, las specs y el código, así que compensa donde pueda encontrar algo. Si el desarrollador ya ha dicho en la conversación si quiere revisar este cambio, haz lo que dijo en lugar de preguntar otra vez. Si lo rechaza, presenta la propuesta marcada como no revisada a petición del desarrollador; si propuesta e implementación estaban autorizadas, la implementación sigue adelante. Si no se puede preguntar a nadie (un subagente, una ejecución programada u otra no interactiva), no lances la revisión: presenta la propuesta marcada como no revisada porque no se pudo preguntar. Registra una revisión rechazada u omitida como indica Rondas. Una propuesta que cambia después de una revisión rechazada u omitida vuelve a ofrecerse para revisión cuando el cambio añade alguna de las señales anteriores. También se pregunta por una segunda ronda de cualquiera de las dos revisiones (ver Rondas).

## Revisor

El revisor es un subagente de contexto limpio, con el modelo que nombre el usuario o, si no, el modelo por defecto del proyecto, indicado siempre de forma explícita en la llamada. Si la llamada falla con ese modelo, dilo y pregunta al usuario cuál usar. Un fork o una continuación de la sesión autora hereda su contexto y no cuenta; tampoco cuenta un subagente que haya escrito el propio trabajo.

Modelo por defecto: _(por definir; anótalo aquí cuando lo decidas)_.

Usa un subagente de propósito general, cuyo rol no compite con el encargo; un tipo de planificación trae un rol integrado que pide un plan de implementación. Las herramientas de cada tipo varían según el cliente y la versión, así que el encargo prohíbe escribir sea cual sea el tipo, y la comprobación de solo lectura de más abajo detecta lo que pueda.

El encargo no controla todo con lo que arranca el revisor: un cliente puede añadir sus propias instrucciones o la memoria del usuario. Pide al revisor que diga si su contexto contenía algo más que el encargo, dile que lo ignore y transmite su respuesta en el informe.

Dale la ruta absoluta del checkout o worktree que se revisa, normalmente el de la rama de la funcionalidad y no un checkout de `main`. Trabaja solo ahí y lee instrucciones, skills y guías, incluido el `CLAUDE.md`, de los ficheros de ese checkout, que son los que el trabajo modifica.

## Entrada

La sesión resuelve la entrada y entrega al revisor los comandos exactos, con cualquier hash de commit ya rellenado, para que ambos lean el mismo trabajo.

**Una propuesta:** cada directorio del cambio OpenSpec que la compone (`proposal.md`, `design.md`, `tasks.md` y las specs delta), por ruta absoluta, y las specs principales que esas deltas modifican.

**Una revisión previa a la PR:** primero fija la base, la rama por defecto del repositorio en el remoto (aquí `origin/main`). Haz fetch; si falla, usa el `origin/main` en caché y di que puede estar desactualizado. Si `git merge-base --is-ancestor HEAD <base>` tiene éxito, la rama ya está integrada o no tiene commits propios y ningún comando puede decir cuáles son su trabajo: pregunta al usuario por la base y si hay que volver a revisar commits ya integrados. Dile al usuario qué base se usó. Después reúne:

- `git diff <base>...HEAD`: el trabajo confirmado en commits;
- `git diff HEAD`: los cambios en el área de preparación y los no preparados;
- `git status --porcelain --untracked-files=all`: los ficheros sin seguimiento, uno por uno;
- `git log <base>..HEAD --oneline`: los commits (dos puntos: con tres se añadirían los commits propios de la base).

Un diff demasiado grande para leerlo entero se lee fichero a fichero; si un área sigue siendo demasiado grande para un revisor, divídela por grupos de ficheros y dilo (ver División).

Si todo está vacío, di que no hay nada que revisar. No lances un revisor para informar después de que no hay hallazgos.

## Contrato

La sesión entrega el contrato; el revisor lee el resto por sí mismo:

- **La petición.** Pega en el encargo la petición del usuario palabra por palabra o, si procede de la guía de la fase en curso, nombra ese único fichero y permítelo de forma explícita. Si la petición no indica un comportamiento esperado (por ejemplo, «revisa el módulo X»), di que el contrato es la propia documentación del código.
- **En una revisión previa a la PR,** el cambio OpenSpec que implementa el trabajo. Los ficheros de documentación que no pertenecen a ningún cambio se juzgan contra la petición y las convenciones de `CLAUDE.md`.
- **En una propuesta,** las reglas de deltas y de archivado de OpenSpec, y la sección «Arquitectura (no negociable)» de `CLAUDE.md`.
- `CLAUDE.md` y las guías que toque el trabajo.

Las razones de la propuesta, la justificación del diseño, las tareas marcadas como hechas y los mensajes de commit son afirmaciones del autor: el encargo dice que se verifiquen, no que se den por buenas. El encargo omite el resumen de la sesión, su razonamiento, lo que cree haber verificado y la respuesta que espera. Dice al revisor que no lea las notas de traspaso, checkpoints, planes y memoria de la propia tarea: los ficheros de `local/` (salvo un fichero de petición permitido arriba), el `progress.md` y el `verification.md` opcionales de un cambio, el directorio de memoria del usuario y `.env`.

## Instrucción y salida

Usa un prompt adversario (encuentra lo que está mal, asume que el autor es excesivamente confiado, no valides ni resumas) con las áreas que mirar:

- **Una propuesta:** requisitos que la petición pide y las deltas omiten o contradicen; identidad de las deltas frente a las specs principales; escenarios que no se pueden probar o que dejan un caso fuera; decisiones de diseño con una suposición no declarada o un fallo sin tratar; tareas que no cubren un requisito o que ordenan de forma insegura un despliegue, una migración o una escritura de datos; requisitos sin su test o su caso en `evals/`; tareas sin marcar `[yo]` o `[agente]`, o marcadas de forma incoherente con lo que exigen; cualquier conflicto con los invariantes de «Arquitectura (no negociable)».
- **Una revisión previa a la PR:** que el código cumpla la petición y las specs; que cada requisito tenga su test o su caso de evals; que se respeten las capas y los invariantes de arquitectura (el LLM solo interpreta; ninguna herramienta del modelo crea citas; fechas con zona horaria; reglas de peligro deterministas y previas al modelo; comandos del mecánico solo desde chats autorizados; secretos fuera del código, los logs, los tests y los commits); entradas externas sin validar con Pydantic; migraciones peligrosas; `TODO(human)` pendientes o que no cumplan su contrato; y dependencias añadidas sin que se hayan consultado.
- **Instrucciones y documentación:** pasos que un agente no puede ejecutar tal como están escritos, contradicciones con otras instrucciones y skills, casos que dejan fuera, afirmaciones sobre herramientas o clientes que no son ciertas y las convenciones de documentación de `CLAUDE.md`.

Pide solo hallazgos, de mayor a menor gravedad, cada uno con su severidad (crítica, alta, media, baja), su ubicación, qué está mal, por qué importa frente al contrato, qué leyó el revisor para concluirlo y una confianza; después, las áreas que examinó y en las que no encontró nada. Esta forma tiene prioridad sobre cualquier skill que el revisor lea, incluidos sus veredictos y criterios de aprobación; el formato de salida del flujo que llama es para el informe de la sesión y el encargo no lo incluye. El revisor no edita ningún fichero, ni siquiera para restaurarlo después, y no ejecuta tests, compilaciones ni nada que escriba cachés o llame a servicios en la nube; el flujo que llama dice qué comprobaciones ejecuta la sesión.

## Comprobación de solo lectura

Antes de lanzar el revisor, registra en el checkout revisado, con cualquier shell POSIX (Git Bash en Windows): `git rev-parse HEAD`, `git branch -vv`, `git stash list`, `git status --porcelain --untracked-files=all` y un hash de `git diff HEAD --binary` y de cada fichero sin seguimiento. No edites el checkout mientras el revisor trabaja. Compara después y no uses la revisión hasta que cualquier diferencia esté explicada; una rama movida por el trabajo de otra sesión es una explicación posible. La comprobación no ve los ficheros ignorados, otros checkouts, ficheros fuera del repositorio, un cambio deshecho antes de terminar, lecturas de los ficheros que el encargo prohíbe ni sistemas externos; el encargo los prohíbe todos.

## Conciliación

Comprueba cada hallazgo contra el trabajo y el código antes de actuar y clasifícalo en este orden:

1. **Contrato mal leído:** el encargo era poco claro o incompleto. Corrige el encargo y clasifica el hallazgo contra el contrato corregido. Cuando el hueco pudo ocultar otros hallazgos (faltaba o era incorrecta una parte del contrato), hace falta una segunda ronda con el encargo corregido (ver Rondas).
2. **Válido y accionable:** cambia el trabajo o, en una revisión que solo informa, recomienda el cambio.
3. **Compromiso válido (trade-off):** regístralo donde lo vea quien lea el trabajo; en una revisión que solo informa, lístalo con su compromiso.
4. **Ruido:** anota por qué no aplica.

No apliques ningún hallazgo sin comprobarlo ni descartes ninguno sin una razón explícita.

## Rondas

Una ronda. Hace falta una segunda cuando una corrección cambió un requisito, una decisión de diseño, una forma de datos o un paso de despliegue o migración; en una revisión previa a la PR, cuando una corrección cambió lo que hace el código; y tras un contrato mal leído que pudo ocultar hallazgos (Conciliación). Las correcciones de redacción y las que solo tocan tests no la necesitan. Cuando haga falta, en cualquiera de las dos revisiones, pregunta al desarrollador antes de ejecutarla, diciendo por qué hace falta y qué correcciones comprobaría, y recomendando a favor o en contra según su riesgo. Si el desarrollador la rechaza o no se puede preguntar, no la ejecutes y lista esas correcciones en el informe como no revisadas de nuevo. La segunda ronda es un revisor nuevo que recibe el trabajo actualizado y no el primer informe. No hagas una tercera ronda sobre la propuesta del mismo cambio ni sobre el trabajo previo a la PR de la misma rama sin preguntar al desarrollador. Un revisor que falla o no devuelve nada no cuenta como ronda: reintenta una vez y después informa de que la revisión no se ejecutó. Lista las correcciones que no se revisaron de nuevo.

Registra cada ronda donde una sesión posterior la encuentre: para una propuesta, una línea en el `verification.md` del cambio (fecha, modelo, trabajo revisado, resultado y correcciones no revisadas de nuevo), un fichero que el revisor no lee; para una revisión previa a la PR, la misma línea en el informe y, cuando la rama tenga un cambio OpenSpec, también en ese fichero. Una revisión de propuesta que no se ejecutó recibe la misma línea en `verification.md`, con la recomendación dada y si el desarrollador la rechazó o no se pudo preguntar, para que una sesión posterior ni vuelva a preguntar ni dé por hecho que se ejecutó.

## División

El trabajo demasiado grande para una lectura, o una rama con varias áreas, puede dividirse: como máximo tres revisores por ronda, cada uno sobre áreas completas (por ejemplo, `api/` y `channels/`; `services/` y `repositories/`; `domain/`, `scheduling/` y migraciones; `evals/` y documentación); pregunta al usuario antes de pasar de ahí. Dividir oculta los hallazgos que cruzan áreas, así que dile a cada revisor qué otras áreas existen y qué ficheros cubren, y comprueba tú la coherencia entre áreas.

## Informe

Dile al usuario: el modelo del revisor; lo que el revisor dijo que contenía su contexto además del encargo, y si incluía conclusiones sobre el trabajo; la base usada y cualquier área o fichero que quedó fuera; los hallazgos por clase, con los que la sesión no pudo confirmar ni refutar listados como abiertos; qué cambió; qué se descartó y por qué; qué se corrigió sin revisarlo de nuevo; el resultado de la comprobación de solo lectura; y que no se usó ningún otro proveedor. Cuando el revisor se ejecutó con el modelo de la propia sesión, dilo: el contexto seguía siendo limpio. Cuando propuesta e implementación estaban autorizadas, muestra el informe e implementa solo cuando no quede ningún hallazgo para que decida el usuario.

## Límites

- **Autorización.** El paso lee y, en la fase de propuesta, edita los artefactos de esa fase. Nunca hace commit, push, despliegue ni escribe en un sistema externo. Cuando un hallazgo válido implique cambiar el texto de la petición, comunícalo como una edición que el usuario debe aprobar.
- **Otros proveedores.** El paso no llama a ninguna CLI ni modelo externo ni lo ofrece. El usuario puede pedir igualmente una revisión con otro modelo, que se haría fuera de esta guía.
- **No disponible.** Si el cliente no puede lanzar un subagente, di que la revisión adversaria no se ejecutó y por qué; el flujo que llama indica qué pasa después.
