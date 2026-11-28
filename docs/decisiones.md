# Decisiones de ingeniería de TallerBot

## 2026-11-28 — Mantener la orientación breve y el detalle técnico dirigido por la tarea

`CLAUDE.md` conserva una orientación breve, las restricciones esenciales, los comandos y los disparadores de lectura. Cada explicación técnica tiene una única guía propietaria en `docs/guias/`, y `AGENTS.md`, si existe, sigue siendo un puntero a `CLAUDE.md`. Así se conserva el conocimiento útil del proyecto y, a la vez, un agente puede cargar el detalle que necesita para su tarea en lugar de leerlo todo al arrancar.

Revisa esta decisión cuando tareas representativas se salten restricciones, no encuentren repetidamente la información relevante o cuesten más de lo debido para completarse bien. El tamaño de un fichero no es por sí solo el criterio de aceptación. El conjunto de guías se mantiene proporcional al proyecto; las entradas de este registro se escriben concisas, de modo que conservan el motivo de una decisión de configuración, de prompt o de arquitectura sin copiar su diseño completo.

## 2026-11-28 — Revocar las credenciales commiteadas en lugar de reescribir el historial

Una credencial encontrada en el repositorio se neutraliza en su emisor y el historial de git se deja intacto. Reescribir el historial no alcanzaría las copias que quedan fuera del repositorio (forks, clones, cachés, imágenes de contenedor, fuentes desplegadas, logs de CI); la revocación inutiliza todas las copias a la vez. Aunque el proyecto lo desarrolle una sola persona, ese argumento sigue valiendo, sobre todo si el repositorio es público como parte del portfolio. Cada credencial se trata de forma individual:

- Una clave de cuenta de servicio de Google Cloud se identifica por el `private_key_id` del fichero commiteado, de modo que otras claves de la misma cuenta siguen funcionando. Antes de revocarla se comprueba su uso registrado (la métrica de Cloud Monitoring `iam.googleapis.com/service_account/key/authn_events_count`) y, si algo la sigue usando, ese consumidor recibe su propia clave de reemplazo antes de la revocación. Como `gcloud iam service-accounts keys disable` ofrece un estado reversible, la clave se desactiva primero y se elimina tras un periodo de observación.
- El token del bot de Telegram se revoca con BotFather, que genera uno nuevo; el valor nuevo se guarda en Secret Manager y se vuelve a registrar el webhook.
- Una clave de API del proveedor de LLM se revoca o se rota desde la consola del proveedor, tras comprobar la fecha de último uso.

Las credenciales se neutralizan antes de empujar una rama que las elimine o las muestre. Como prevención, `.env` y los ficheros de credenciales (`credentials*.json`, `client_secret*.json`, `token*.json`) están en `.gitignore`.

Revisa esta decisión si un emisor no puede revocar una credencial commiteada, o si lo expuesto no es una credencial revocable (por ejemplo, datos personales reales commiteados por error): cualquiera de los dos casos puede justificar reescribir el historial además de revocar.

## 2026-11-28 — Revisar las propuestas terminadas y el trabajo previo a la PR con un subagente de contexto limpio

Una propuesta OpenSpec terminada y el trabajo de una rama antes de la PR los revisa un subagente separado con contexto limpio, con el modelo más potente disponible salvo que el usuario nombre otro, y la sesión que escribió el trabajo comprueba después cada hallazgo contra el código antes de actuar sobre él ([revisión adversaria](guias/revision-adversaria.md)). Una sesión que revisa su propio trabajo arrastra el razonamiento que lo produjo y tiende a confirmarlo. Modelo del revisor por defecto: _(por definir; anótalo aquí cuando lo decidas y revísalo cuando cambie la lista de modelos del cliente)_.

El protocolo vive en una sola guía. La revisión de una propuesta no se ejecuta en cada propuesta: la sesión pregunta primero al desarrollador, con una recomendación razonada según el riesgo y la complejidad del cambio, y una revisión que no se ejecuta se presenta y se registra como tal. Una segunda ronda, en cualquiera de las dos revisiones, también se pregunta en lugar de ejecutarse. La revisión previa a la PR sí lanza su revisor sin preguntar, porque quiero ese rigor antes de integrar. El motivo del límite es el coste: una revisión vuelve a leer instrucciones, petición, specs y código, consume ventana de uso y cuota, y lo que puede encontrar depende de cuánto pueda fallar el cambio.

El encargo no incluye el resumen de la sesión, su razonamiento ni sus notas de traspaso, para que el revisor juzgue el trabajo y no el relato del autor; lo que un cliente añade por su cuenta al contexto de un subagente, como la memoria del usuario, el encargo solo puede decirle que lo ignore y lo cuente. Cuando no puede ejecutarse ningún subagente, una propuesta se presenta marcada como no revisada, porque la propuesta en sí sigue llegando al usuario; en la revisión previa a la PR, en cambio, el flujo de cierre ofrece una revisión etiquetada hecha por la propia sesión, porque su única salida es la revisión.

Se descartaron tres alternativas. Una segunda ronda fija cuesta una ejecución de un modelo potente cuando no cambió nada sustancial. Dejar que el revisor edite el trabajo elimina la comprobación que hace la sesión sobre lo que dice el revisor. Incluir una oferta de revisión con otro modelo en este paso automático preguntaría por otro proveedor en cada propuesta y cada PR; el usuario puede pedirla igualmente cuando quiera.

Revisa esta decisión si las revisiones devuelven solo ruido, si el coste por ejecución pasa a preocupar, si el cliente incorpora un revisor que corra en otra familia de modelos, o si las propuestas cuya revisión no se ejecutó (registradas en su `verification.md`) empiezan a dejar pasar defectos que luego detecta la revisión previa a la PR o producción.
