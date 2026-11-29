-- Consultas del laboratorio 2.8 como funciones SQL (design.md, decisión 2).
-- La hora actual llega como parámetro (p_now): nunca se usa now() dentro.
-- Depende de sql/schema_draft.sql.

-- 1) Periodos ocupados de un mecánico en [p_from, p_to): citas confirmadas y bloqueos.
--    Devuelve el periodo completo de cada fila, aunque empiece antes o termine después del
--    intervalo. && sobre rangos [) : una cita que termina justo en p_from no aparece.
--    Los días de cierre no entran: son días enteros y los trata el motor de disponibilidad.
CREATE OR REPLACE FUNCTION busy_periods(p_mechanic_id bigint, p_from timestamptz, p_to timestamptz)
RETURNS TABLE (kind text, period tstzrange)
LANGUAGE sql STABLE AS $$
    SELECT busy.kind, busy.period
    FROM (
        SELECT 'appointment' AS kind, a.period
        FROM appointments a
        WHERE a.mechanic_id = p_mechanic_id
          AND a.status = 'confirmed'
          AND a.period && tstzrange(p_from, p_to, '[)')
        UNION ALL
        SELECT 'block', b.period
        FROM agenda_blocks b
        WHERE b.mechanic_id = p_mechanic_id
          AND b.period && tstzrange(p_from, p_to, '[)')
    ) AS busy
    ORDER BY lower(busy.period), busy.kind
$$;

-- 2) Próximas citas confirmadas de un cliente: las que empiezan en p_now o después.
CREATE OR REPLACE FUNCTION upcoming_appointments(p_customer_id bigint, p_now timestamptz)
RETURNS TABLE (appointment_id bigint, starts_at timestamptz, ends_at timestamptz, service_name text)
LANGUAGE sql STABLE AS $$
    SELECT a.id, lower(a.period), upper(a.period), s.name
    FROM appointments a
    JOIN service_types s ON s.code = a.service_type
    WHERE a.customer_id = p_customer_id
      AND a.status = 'confirmed'
      AND lower(a.period) >= p_now
    ORDER BY lower(a.period)
$$;

-- 3) Citas confirmadas que empiezan el mismo día que p_now, en hora de Madrid.
--    AT TIME ZONE sobre un timestamptz devuelve la hora de reloj de Madrid; ::date se queda con
--    el día. LEFT JOIN a vehicles: una cita sin vehículo también aparece (con plate NULL).
CREATE OR REPLACE FUNCTION todays_appointments(p_now timestamptz)
RETURNS TABLE (appointment_id bigint, starts_at timestamptz, ends_at timestamptz,
               customer_name text, plate text, service_name text)
LANGUAGE sql STABLE AS $$
    SELECT a.id, lower(a.period), upper(a.period), c.name, v.plate, s.name
    FROM appointments a
    JOIN customers c ON c.id = a.customer_id
    LEFT JOIN vehicles v ON v.id = a.vehicle_id
    JOIN service_types s ON s.code = a.service_type
    WHERE a.status = 'confirmed'
      AND (lower(a.period) AT TIME ZONE 'Europe/Madrid')::date
        = (p_now AT TIME ZONE 'Europe/Madrid')::date
    ORDER BY lower(a.period)
$$;
