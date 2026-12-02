# TallerBot

Sistema de reserva de citas para un taller mecánico ficticio, **Taller Norte**. Los clientes escriben por Telegram, un LLM entiende qué necesitan y el sistema les ofrece huecos reales de la agenda del mecánico. La cita queda confirmada cuando el cliente elige uno.

Es un proyecto de aprendizaje y de portfolio. Todos los datos son sintéticos.

## La idea

Un cliente escribe al bot: «me pita el coche al frenar, ¿me lo podéis ver?». En segundos recibe tres o cuatro huecos con botones, según lo urgente que sea. Al pulsar uno, la cita queda confirmada y el mecánico recibe el aviso en su Telegram.

```
Mensaje del cliente
  → guardarraíl de peligro (reglas fijas)
  → clasificador LLM (tipo de mensaje, urgencia y datos)
  → motor de huecos (horario, bloqueos y citas)
  → oferta con botones (caduca en 15 minutos)
  → el cliente pulsa → reserva → confirmación al cliente y aviso al mecánico
```

## Principios

Son los límites que no se negocian. El detalle está en [CLAUDE.md](CLAUDE.md).

- **El LLM solo interpreta.** Clasifica el mensaje y extrae datos. Los huecos, las reservas y los permisos son código determinista, y ninguna herramienta del modelo crea citas.
- **Una cita solo la crea una acción explícita**: un botón del cliente o una orden del mecánico, validada en el servidor (oferta vigente, del mismo chat y hueco libre).
- **La base de datos garantiza que no hay solapes.** La agenda vive en PostgreSQL y una restricción de exclusión impide dos citas confirmadas a la vez para el mismo mecánico. Las reservas son idempotentes.
- **Las reglas de peligro van antes del modelo** y solo pueden subir la urgencia.
- **Fechas siempre con zona horaria**; la zona del taller es Europe/Madrid.
- **Los secretos nunca están en el código**: solo en variables de entorno o en Secret Manager.

## Stack

Python 3.12 con uv, FastAPI y Pydantic v2; PostgreSQL 16 con SQLAlchemy 2 y Alembic; Telegram Bot API por webhook; Gemini detrás de una interfaz de proveedor propia; pytest y Ruff; GitHub Actions y Google Cloud (Cloud Run, Cloud SQL y Secret Manager).

## Estado

Está en construcción: la fase 1 es la reserva de punta a punta por Telegram, desplegada en Google Cloud. La conversación de varios turnos, los cambios y anulaciones y la gestión completa de la agenda por el mecánico quedan para la fase 2.

El trabajo se hace con [OpenSpec](https://github.com/Fission-AI/OpenSpec): los requisitos vigentes están en [openspec/specs/](openspec/specs/) y cada cambio en curso en `openspec/changes/`. Todavía no hay API ni Docker Compose; la base de datos local, las migraciones y los datos sintéticos se preparan con la [guía de desarrollo](docs/guias/desarrollo.md).

## Documentación

- [docs/README.md](docs/README.md): índice de las guías, con la guía de cada tarea.
- [CLAUDE.md](CLAUDE.md): instrucciones del proyecto y reglas de arquitectura.
- [Plan de aprendizaje](docs/guias/plan-tallerbot.pdf) y [guía de la fase 1](docs/guias/guia-fase-1-tallerbot.pdf).
