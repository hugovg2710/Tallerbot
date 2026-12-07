---
name: fechas-con-zona
description: Úsala siempre que escribas, revises o pruebes código, SQL o specs que manejen fechas, horas, horarios, huecos, citas, bloqueos, agenda o rangos de tiempo en TallerBot, incluido el motor de disponibilidad (scheduling/).
---

# Fechas y horas en TallerBot

- Todo instante lleva zona: `datetime` con `tzinfo`; en PostgreSQL, `timestamptz`. Nunca `datetime.now()` sin zona ni `datetime.utcnow()`.
- Zona del taller: `Europe/Madrid`, con `zoneinfo.ZoneInfo`. Nunca desfases fijos como `+01:00`. Los repositorios la toman de `WORKSHOP_ZONE` (`repositories/local_time.py`); `domain/` y `scheduling/` no importan de ahí: reciben la zona como parámetro.
- El horario semanal es hora de reloj (`time`), no un instante. Se convierte a instantes día a día con `datetime.combine(day, t, tzinfo=tz)`, para que el cambio de hora lo resuelva `ZoneInfo`.
- Día de la semana con `date.weekday()`: 0 es lunes.
- Intervalos semiabiertos `[inicio, fin)`: un hueco puede terminar justo cuando empieza otro, y `<=` al comprobar que cabe. En SQL, `tstzrange(..., '[)')`.
- Duraciones y fines en tiempo real, no de reloj: la suma de `timedelta` entre dos `datetime` de la misma zona es aritmética de reloj, así que el fin se calcula pasando por UTC, como hace `TimeSlot.end`. Compara instantes en UTC si pueden venir en zonas distintas.
- Una hora local sin zona solo se acepta en la frontera, con `to_instant`: la que no existe o se repite por el cambio de hora se rechaza, no se adivina.
- La hora actual se inyecta (`now`, `not_before` o un reloj); `domain/`, `scheduling/` y los servicios no llaman a `now()`, para que los tests den lo mismo cualquier día.
- No modifiques las listas de entrada: `sorted(x)`, no `x.sort()`.
- Tests: siempre un caso del cambio de hora (último domingo de marzo y de octubre; p. ej. lunes 29 de marzo de 2027, 9:00 Madrid = 7:00 UTC) y uno de citas contiguas. Fechas fijas, nunca la de hoy.
- Las fechas que lee el cliente se escriben en español con código propio, nunca con el locale del sistema.
