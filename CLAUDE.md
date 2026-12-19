# TallerBot
Sistema de reserva de citas para un taller mecánico ficticio (Taller Norte).
Los clientes escriben por Telegram; un LLM clasifica el mensaje (tipo y
urgencia) y, si piden cita, el sistema ofrece huecos de la agenda del
mecánico y la cita queda confirmada cuando el cliente elige uno. El mecánico
gestiona la agenda y escribe a los clientes desde Telegram.
Proyecto de aprendizaje y portfolio. Plan: docs/guias/plan-tallerbot.pdf.
Guía de la fase en curso: docs/guias/.
docs/ y openspec/ existen solo en local (están en .gitignore): no los añadas
a git ni los enlaces desde el README.

## Por dónde empezar
- Lee este fichero y la guía de la fase en curso (docs/guias/) antes de
 trabajar. Al retomar un trabajo, lee primero el cambio OpenSpec activo y su
 tasks.md. No cargues el resto de guías salvo que las dependencias lo exijan.
- Si algo no está claro, revisa antes el código y la conversación; si la duda
 persiste, pregunta. No inventes requisitos ni hagas cambios más allá de lo
 pedido.

## Stack
- Python 3.12, uv, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, psycopg 3
- PostgreSQL 16 (btree_gist; pgvector desde la fase 3)
- Telegram Bot API por webhook, con httpx
- Gemini detrás de una interfaz de proveedor propia; LangGraph desde la fase 2
- pytest, Ruff, GitHub Actions; Google Cloud (Cloud Run, Cloud SQL, Secret Manager)

## Comandos
- Instalar dependencias: uv sync
- Tests (necesitan PostgreSQL): uv run --env-file .env pytest
- Lint y formato: uv run ruff check . && uv run ruff format --check .
- Entorno local: docker compose up -d
- Solo la base de datos: docker compose up -d --wait db
- Migraciones: uv run --env-file .env alembic upgrade head
- Datos sintéticos: uv run --env-file .env python data/synthetic/seed.py
- Base local, semilla, tests y MCP en detalle: docs/guias/desarrollo.md
- Bot en local (sondeo; necesita la base): uv run --env-file .env python -m tallerbot.channels.telegram.polling
- Evals (modelo real, gasta cuota; nunca en CI): uv run --env-file .env python -m evals.run --pause 6

## Arquitectura (no negociable)
- Capas: api/ y channels/ -> services/ -> repositories/. domain/ y
 scheduling/ no dependen de infraestructura.
- Excepción: api/ y el punto de entrada del sondeo
 (channels/telegram/polling.py) pueden crear el motor y las sesiones de db/;
 api/ puede además reconocer los errores de la base para traducirlos a
 respuestas HTTP. Las consultas solo van en repositories/.
- api/ puede usar los adaptadores de channels/ (modelos y dispatch). Al
 revés no: channels/ no importa api/, y services/ no importa ninguno de
 los dos (la interfaz de canal vive en services/channel.py).
- Toda entrada externa (webhooks, LLM, ficheros) se valida con Pydantic.
- El LLM solo interpreta: tipo de mensaje, urgencia y datos extraídos.
 Huecos, ventanas por urgencia, reservas y permisos son código determinista.
- Una cita solo se crea o cambia por una acción explícita del cliente (botón)
 o del mecánico, validada en el servidor: oferta vigente, del mismo chat,
 hueco libre. Ninguna herramienta del modelo crea citas.
- La agenda vive en PostgreSQL; una restricción de exclusión impide solapes.
 Las reservas son idempotentes.
- Por ahora no hay reglas deterministas de peligro: la urgencia la decide el
 modelo y se mide con evals (decisión del 2026-12-13, en docs/decisiones.md).
 Si se añaden, se ejecutan antes del modelo y solo pueden subir la urgencia.
- Todo cambio de una cita notifica a la otra parte.
- Fechas siempre con zona horaria (timestamptz); zona del taller Europe/Madrid.
- Los comandos del mecánico solo se aceptan desde chats autorizados.
- Secretos solo en variables de entorno o Secret Manager. Nunca en código,
 logs, tests ni commits. No leas ni modifiques .env (mantén .env.example con
 los nombres de las variables, sin valores). Solo datos sintéticos.

## Forma de trabajo
- Todo cambio no trivial pasa por OpenSpec: /opsx:propose -> /clarificar ->
 /opsx:apply -> /cerrar-cambio -> /opsx:archive.
- Antes de proponer un cambio, hazme preguntas sobre lo que no esté claro.
 No decidas por mí lo que me hayas preguntado.
- Los comandos de terminal los ejecuta siempre el usuario, también dentro de
  los pasos de OpenSpec (/opsx:propose, /clarificar, /opsx:apply,
  /cerrar-cambio, /opsx:archive), para saber qué está haciendo: el agente da
  cada comando, explica qué hace e indica el resultado esperado, y espera la
  salida. Incluye openspec, pytest, Ruff, evals, git y todo lo demás. Para leer
  y editar ficheros usa sus herramientas de ficheros.
- En /clarificar y al preparar un cambio, no hagas preguntas cuya respuesta sea
  obvia: si solo hay una respuesta sensata, tómala y anótala como supuesto.
  Pregunta solo lo que cambie el código o los tests y tenga varias respuestas
  razonables.
- El agente escribe siempre el código (también los tests, el SQL, las
 migraciones y la configuración). Esto prevalece sobre las guías: las marcas
 [yo] o los ejercicios "escribe tú" de docs/guias/ los hace el agente; el
 usuario los revisa y valida. El objetivo del usuario es entender y validar,
 no escribirlo. Por eso, tras cada pieza:
 explica qué hace y por qué se decidió así, señala qué debe revisar el
 usuario y, si ayuda, hazle una pregunta de comprobación. No dejes
 TODO(human) ni tareas pendientes para el usuario.
- Cada requisito tiene un test (si es determinista) o un caso en evals/
 (si depende del modelo). Indica cuál en la descripción del cambio.
- Cambios pequeños. No añadas dependencias sin preguntar.
- Si un cambio añade, quita o sustituye un modelo o proveedor de IA, o cambia
 su propósito, actualiza su documentación en el mismo cambio.
- La documentación afectada por un cambio se actualiza en ese mismo cambio:
 guías, enlaces y specs, eliminando lo que quede obsoleto. No dupliques datos
 que cambian con frecuencia. El estado temporal de la tarea va en tasks.md,
 no en las guías.
- Elimina los scripts auxiliares y parches desechables al terminar.
 local_output_* y los JSON de sesión generados no se versionan.
- Antes de dar algo por terminado: tests, Ruff y evals en verde. Indica qué
 se comprobó y qué queda incierto.

## Estilo
- Código, identificadores y commits en inglés (Conventional Commits).
- Los mensajes de commit no hacen referencia a OpenSpec: ni en el scope, ni
 en el asunto, ni en el cuerpo. Describen el cambio en sí.
- Specs y documentación interna en español; textos para el cliente en español.
- Responde siempre en español.
- Type hints en todas las funciones públicas. Docstrings breves.
- Al explicar Python, céntrate en Python (sin comparaciones con PHP) y
 explica el porqué de la decisión, no solo el código.
