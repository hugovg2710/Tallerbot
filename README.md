# TallerBot

Sistema de reserva de citas para un taller mecánico ficticio, **Taller Norte**. Los clientes escriben por Telegram, un LLM entiende qué necesitan y el sistema les ofrece huecos reales de la agenda del mecánico. La cita queda confirmada cuando el cliente elige uno.

Es un proyecto de aprendizaje y de portfolio. Todos los datos son sintéticos.

## La idea

Un cliente escribe al bot: «me pita el coche al frenar, ¿me lo podéis ver?». En segundos recibe tres o cuatro huecos con botones, según lo urgente que sea. Al pulsar uno, la cita queda confirmada y el mecánico recibe el aviso en su Telegram.

```
Mensaje del cliente
  → clasificador LLM (tipo de mensaje, urgencia y datos)
  → motor de huecos (horario, bloqueos y citas)
  → oferta con botones (caduca en 15 minutos)
  → el cliente pulsa → reserva → confirmación al cliente y aviso al mecánico
```

## Stack

Python 3.12 con uv, FastAPI y Pydantic v2; PostgreSQL 16 con SQLAlchemy 2 y Alembic; Telegram Bot API por webhook; Gemini detrás de una interfaz de proveedor propia; pytest y Ruff; GitHub Actions y Google Cloud (Cloud Run, Cloud SQL y Secret Manager).

## Estado

Está en construcción: la fase 1 es la reserva de punta a punta por Telegram, desplegada en Google Cloud. La conversación de varios turnos, los cambios y anulaciones y la gestión completa de la agenda por el mecánico quedan para la fase 2.

Por ahora hay una API mínima, con una comprobación de salud (`GET /health`), y un entorno local con Docker Compose.

El clasificador ya existe, aunque todavía no lo llama ningún canal. Recibe el mensaje y devuelve el tipo, la urgencia y los datos que el cliente mencione. Se mide con un conjunto de mensajes sintéticos etiquetados, entre ellos casos de peligro, mensajes coloquiales e intentos de manipular el modelo, y una parte reservada que no se usa para ajustar el prompt. La última medición cumple los objetivos de exactitud de tipo y de urgencia y detecta todos los mensajes de peligro de esa parte.

## Documentación

- [CLAUDE.md](CLAUDE.md): instrucciones del proyecto y reglas de arquitectura.
