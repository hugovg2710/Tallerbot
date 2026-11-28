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

## 2026-11-28 — No usar revisiones adversarias por ahora

Las propuestas OpenSpec y el trabajo previo a la PR no pasan por una revisión adversaria con un subagente de contexto limpio. Era una práctica heredada de otro proyecto con varios servicios y desarrolladores; en TallerBot, proyecto de aprendizaje de una sola persona, la revisión la cubren `/clarificar` antes de aplicar, `/cerrar-cambio` con el subagente `spec-reviewer` antes de archivar y la validación del propio usuario. Una revisión adicional consumiría cuota y tiempo sin un riesgo que la justifique.

Revisa esta decisión si los cambios empiezan a dejar pasar defectos que `/clarificar` y `spec-reviewer` no detectan, o cuando el proyecto llegue a cambios de más riesgo (despliegue, migraciones con datos, seguridad).
