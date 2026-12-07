-- Comprobaciones autocomprobadas del cambio database-schema.
-- Cada escenario de openspec/changes/database-schema/specs/database/spec.md es un bloque
-- que lanza «FALLO: <escenario>» si el resultado no es el esperado y emite «OK: <escenario>»
-- si lo es. El primer fallo detiene el script (ON_ERROR_STOP=1).
--
-- Se ejecuta en una base temporal, nunca en «tallerbot». En bash, desde la raíz del repositorio
-- con la base de Compose arrancada (en WSL sin integración de Docker, usa DOCKER=docker.exe):
--
--   ( D="${DOCKER:-docker} compose exec -T db psql -U tallerbot -v ON_ERROR_STOP=1 -q"
--     $D -d postgres -c 'DROP DATABASE IF EXISTS tallerbot_checks' -c 'CREATE DATABASE tallerbot_checks' \
--       && cat sql/schema_draft.sql sql/queries.sql sql/checks.sql | $D -d tallerbot_checks; \
--       status=$?; $D -d postgres -c 'DROP DATABASE IF EXISTS tallerbot_checks'; exit $status )
--
-- Los paréntesis lo ejecutan en una subshell: el «exit» final no cierra tu terminal.
-- Cada escenario va entre BEGIN y ROLLBACK, así que no deja datos para el siguiente.
-- Solo datos sintéticos.

SET client_min_messages = notice;
-- Zona de sesión lejana a Madrid a propósito: si una consulta olvidara AT TIME ZONE
-- 'Europe/Madrid', usaría esta zona y fallaría (en UTC, algunos errores pasarían).
SET TIME ZONE 'America/New_York';

-- ---------------------------------------------------------------------------
-- Ayudantes (en pg_temp: desaparecen al cerrar la sesión)
-- ---------------------------------------------------------------------------

CREATE FUNCTION pg_temp.ok(p_scenario text) RETURNS void LANGUAGE plpgsql AS $$
BEGIN
    RAISE NOTICE 'OK: %', p_scenario;
END $$;

CREATE FUNCTION pg_temp.check(p_condition boolean, p_scenario text, p_detail text DEFAULT '')
RETURNS void LANGUAGE plpgsql AS $$
BEGIN
    IF p_condition IS NOT TRUE THEN
        RAISE EXCEPTION 'FALLO: % %', p_scenario, p_detail;
    END IF;
END $$;

-- ---------------------------------------------------------------------------
-- Carga limpia
-- ---------------------------------------------------------------------------

BEGIN;
DO $$ BEGIN
    PERFORM pg_temp.check(
        (SELECT count(*) FROM information_schema.tables
          WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
            AND table_name IN ('mechanics', 'working_hours', 'workshop_closures', 'agenda_blocks',
                               'service_types', 'customers', 'vehicles', 'appointments',
                               'booking_offers', 'messages', 'inbound_events')) = 11,
        'Carga limpia', '(faltan tablas)');
    PERFORM pg_temp.check(EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'btree_gist'),
        'Carga limpia', '(falta btree_gist)');
    PERFORM pg_temp.ok('Carga limpia');
END $$;
ROLLBACK;

-- ---------------------------------------------------------------------------
-- Instantes con zona horaria
-- ---------------------------------------------------------------------------

BEGIN;
DO $$ BEGIN
    PERFORM pg_temp.check(
        NOT EXISTS (SELECT 1 FROM information_schema.columns
                     WHERE table_schema = 'public' AND data_type = 'timestamp without time zone'),
        'Sin timestamp sin zona');
    PERFORM pg_temp.ok('Sin timestamp sin zona');
END $$;
ROLLBACK;

-- ---------------------------------------------------------------------------
-- Ayudantes de datos y datos base (sintéticos, confirmados una sola vez)
-- ---------------------------------------------------------------------------

-- Hora de reloj de Madrid -> instante. Con un nombre de zona, no con un desfase fijo.
CREATE FUNCTION pg_temp.at_madrid(p_wall_clock text) RETURNS timestamptz LANGUAGE sql STABLE AS $$
    SELECT p_wall_clock::timestamp AT TIME ZONE 'Europe/Madrid'
$$;

-- Periodo [desde, hasta) a partir de dos horas de reloj de Madrid.
CREATE FUNCTION pg_temp.p(p_from text, p_to text) RETURNS tstzrange LANGUAGE sql STABLE AS $$
    SELECT tstzrange(pg_temp.at_madrid(p_from), pg_temp.at_madrid(p_to), '[)')
$$;

CREATE FUNCTION pg_temp.mech(p_chat text) RETURNS bigint LANGUAGE sql STABLE AS $$
    SELECT id FROM mechanics WHERE telegram_chat_id = p_chat
$$;

CREATE FUNCTION pg_temp.cust(p_chat text) RETURNS bigint LANGUAGE sql STABLE AS $$
    SELECT id FROM customers WHERE telegram_chat_id = p_chat
$$;

-- Ejecuta cada sentencia y exige que falle con el SQLSTATE indicado. Un error distinto
-- (una errata, otra restricción) no cuenta como acierto: detiene el script.
CREATE FUNCTION pg_temp.expect_error(p_scenario text, p_sqlstate text, VARIADIC p_statements text[])
RETURNS void LANGUAGE plpgsql AS $$
DECLARE
    v_statement text;
    v_failed    boolean;
    v_state     text;
    v_message   text;
BEGIN
    FOREACH v_statement IN ARRAY p_statements LOOP
        v_failed := false;
        BEGIN
            EXECUTE v_statement;
        EXCEPTION WHEN OTHERS THEN
            v_failed := true;
            v_state := SQLSTATE;
            v_message := SQLERRM;
        END;
        IF NOT v_failed THEN
            RAISE EXCEPTION 'FALLO: % (se esperaba el error % y no hubo error en: %)',
                p_scenario, p_sqlstate, v_statement;
        END IF;
        IF v_state <> p_sqlstate THEN
            RAISE EXCEPTION 'FALLO: % (se esperaba el error % y llegó %: %)',
                p_scenario, p_sqlstate, v_state, v_message;
        END IF;
    END LOOP;
END $$;

INSERT INTO service_types (code, name, duration_minutes) VALUES
    ('oil_change',       'Cambio de aceite y filtro',   60),
    ('maintenance',      'Revisión periódica',          120),
    ('brakes',           'Frenos',                      90),
    ('tyres',            'Neumáticos',                  60),
    ('diagnosis',        'Diagnóstico',                 60),
    ('electrical',       'Electricidad y batería',      90),
    ('air_conditioning', 'Aire acondicionado',          60),
    ('spark_plugs',      'Bujías y encendido',          60),
    ('suspension',       'Suspensión y amortiguadores', 120),
    ('wheel_alignment',  'Alineación y equilibrado',    60),
    ('pre_itv',          'Revisión previa a la ITV',    60),
    ('other',            'Otros',                       NULL);

INSERT INTO mechanics (name, telegram_chat_id) VALUES
    ('Mecánico Uno', 'mech-1'),
    ('Mecánico Dos', 'mech-2');

INSERT INTO customers (name, telegram_chat_id) VALUES
    ('Cliente Uno', 'cust-1'),
    ('Cliente Dos', 'cust-2');

INSERT INTO vehicles (customer_id, plate, make, model) VALUES
    (pg_temp.cust('cust-1'), '1234BCD', 'Marca A', 'Modelo A');

-- Inserta una cita (por defecto: confirmada, cliente cust-1, frenos, urgencia media).
CREATE FUNCTION pg_temp.appt(
    p_mech text, p_from text, p_to text,
    p_status text DEFAULT 'confirmed', p_key text DEFAULT NULL,
    p_cust text DEFAULT 'cust-1', p_plate text DEFAULT NULL, p_service text DEFAULT 'brakes',
    p_urgency text DEFAULT 'medium'
) RETURNS bigint LANGUAGE sql AS $$
    INSERT INTO appointments (mechanic_id, customer_id, vehicle_id, service_type, period, status,
                              urgency, idempotency_key)
    VALUES (pg_temp.mech(p_mech), pg_temp.cust(p_cust),
            (SELECT id FROM vehicles WHERE plate = p_plate), p_service,
            pg_temp.p(p_from, p_to), p_status, p_urgency, p_key)
    RETURNING id
$$;

-- ---------------------------------------------------------------------------
-- Citas confirmadas sin solapes por mecánico
-- ---------------------------------------------------------------------------

BEGIN;
DO $$ BEGIN
    PERFORM pg_temp.appt('mech-1', '2026-12-04 10:00', '2026-12-04 11:00');
    PERFORM pg_temp.expect_error('Solape rechazado', '23P01',
        $q$SELECT pg_temp.appt('mech-1', '2026-12-04 10:30', '2026-12-04 11:30')$q$);
    PERFORM pg_temp.ok('Solape rechazado');
END $$;
ROLLBACK;

BEGIN;
DO $$ BEGIN
    PERFORM pg_temp.appt('mech-1', '2026-12-04 10:00', '2026-12-04 11:00');
    PERFORM pg_temp.appt('mech-1', '2026-12-04 11:00', '2026-12-04 12:00');
    PERFORM pg_temp.check((SELECT count(*) FROM appointments) = 2, 'Citas contiguas aceptadas');
    PERFORM pg_temp.ok('Citas contiguas aceptadas');
END $$;
ROLLBACK;

BEGIN;
DO $$ BEGIN
    PERFORM pg_temp.appt('mech-1', '2026-12-04 10:00', '2026-12-04 11:00');
    PERFORM pg_temp.appt('mech-2', '2026-12-04 10:00', '2026-12-04 11:00');
    PERFORM pg_temp.check((SELECT count(*) FROM appointments) = 2, 'Otro mecánico a la misma hora');
    PERFORM pg_temp.ok('Otro mecánico a la misma hora');
END $$;
ROLLBACK;

BEGIN;
DO $$
DECLARE v_id bigint;
BEGIN
    v_id := pg_temp.appt('mech-1', '2026-12-04 10:00', '2026-12-04 11:00');
    UPDATE appointments SET status = 'cancelled' WHERE id = v_id;
    PERFORM pg_temp.appt('mech-1', '2026-12-04 10:00', '2026-12-04 11:00');
    PERFORM pg_temp.check((SELECT count(*) FROM appointments WHERE status = 'confirmed') = 1,
        'Una cita cancelada libera el hueco');
    PERFORM pg_temp.ok('Una cita cancelada libera el hueco');
END $$;
ROLLBACK;

BEGIN;
DO $$ BEGIN
    PERFORM pg_temp.appt('mech-1', '2026-12-04 10:00', '2026-12-04 11:00', 'cancelled');
    PERFORM pg_temp.appt('mech-1', '2026-12-04 10:00', '2026-12-04 11:00');
    PERFORM pg_temp.expect_error('Reactivar una cita que choca', '23P01',
        $q$UPDATE appointments SET status = 'confirmed' WHERE status = 'cancelled'$q$);
    PERFORM pg_temp.ok('Reactivar una cita que choca');
END $$;
ROLLBACK;

-- 28-mar-2027: a las 02:00 el reloj salta a las 03:00. 01:30-03:30 en el reloj es 1 hora real
-- (00:30-01:30 UTC), así que 03:00-04:00 (01:00-02:00 UTC) solapa y 03:30-04:30 es contigua.
BEGIN;
DO $$ BEGIN
    PERFORM pg_temp.appt('mech-1', '2027-03-28 01:30', '2027-03-28 03:30');
    PERFORM pg_temp.check(
        upper(pg_temp.p('2027-03-28 01:30', '2027-03-28 03:30'))
          - lower(pg_temp.p('2027-03-28 01:30', '2027-03-28 03:30')) = interval '1 hour',
        'Cita que cruza el cambio de hora', '(la cita debería durar 1 hora real)');
    PERFORM pg_temp.expect_error('Cita que cruza el cambio de hora', '23P01',
        $q$SELECT pg_temp.appt('mech-1', '2027-03-28 03:00', '2027-03-28 04:00')$q$);
    PERFORM pg_temp.appt('mech-1', '2027-03-28 03:30', '2027-03-28 04:30');
    PERFORM pg_temp.ok('Cita que cruza el cambio de hora');
END $$;
ROLLBACK;

-- ---------------------------------------------------------------------------
-- Periodos semiabiertos válidos (citas y bloqueos)
-- ---------------------------------------------------------------------------

BEGIN;
DO $$ BEGIN
    PERFORM pg_temp.expect_error('Rango cerrado rechazado', '23514',
        $q$INSERT INTO appointments (mechanic_id, customer_id, service_type, period, urgency)
           VALUES (pg_temp.mech('mech-1'), pg_temp.cust('cust-1'), 'brakes',
                   tstzrange(pg_temp.at_madrid('2026-12-04 10:00'),
                             pg_temp.at_madrid('2026-12-04 11:00'), '[]'), 'low')$q$,
        $q$INSERT INTO agenda_blocks (mechanic_id, period)
           VALUES (pg_temp.mech('mech-1'),
                   tstzrange(pg_temp.at_madrid('2026-12-04 10:00'),
                             pg_temp.at_madrid('2026-12-04 11:00'), '[]'))$q$);
    PERFORM pg_temp.ok('Rango cerrado rechazado');
END $$;
ROLLBACK;

BEGIN;
DO $$ BEGIN
    PERFORM pg_temp.expect_error('Rango vacío rechazado', '23514',
        $q$SELECT pg_temp.appt('mech-1', '2026-12-04 10:00', '2026-12-04 10:00')$q$,
        $q$INSERT INTO agenda_blocks (mechanic_id, period)
           VALUES (pg_temp.mech('mech-1'), pg_temp.p('2026-12-04 10:00', '2026-12-04 10:00'))$q$);
    PERFORM pg_temp.ok('Rango vacío rechazado');
END $$;
ROLLBACK;

BEGIN;
DO $$ BEGIN
    PERFORM pg_temp.expect_error('Rango sin límite rechazado', '23514',
        $q$INSERT INTO appointments (mechanic_id, customer_id, service_type, period, urgency)
           VALUES (pg_temp.mech('mech-1'), pg_temp.cust('cust-1'), 'brakes',
                   tstzrange(pg_temp.at_madrid('2026-12-04 10:00'), NULL, '[)'), 'low')$q$,
        $q$INSERT INTO appointments (mechanic_id, customer_id, service_type, period, urgency)
           VALUES (pg_temp.mech('mech-1'), pg_temp.cust('cust-1'), 'brakes',
                   tstzrange(NULL, pg_temp.at_madrid('2026-12-04 11:00'), '[)'), 'low')$q$,
        $q$INSERT INTO agenda_blocks (mechanic_id, period)
           VALUES (pg_temp.mech('mech-1'), tstzrange(pg_temp.at_madrid('2026-12-04 10:00'), NULL, '[)'))$q$,
        $q$INSERT INTO agenda_blocks (mechanic_id, period)
           VALUES (pg_temp.mech('mech-1'), tstzrange(NULL, pg_temp.at_madrid('2026-12-04 11:00'), '[)'))$q$,
        -- 'infinity' es un valor, no la falta de límite: upper_inf da false y hace falta isfinite.
        $q$INSERT INTO appointments (mechanic_id, customer_id, service_type, period, urgency)
           VALUES (pg_temp.mech('mech-1'), pg_temp.cust('cust-1'), 'brakes',
                   tstzrange(pg_temp.at_madrid('2026-12-04 10:00'), 'infinity', '[)'), 'low')$q$,
        $q$INSERT INTO agenda_blocks (mechanic_id, period)
           VALUES (pg_temp.mech('mech-1'), tstzrange('-infinity', pg_temp.at_madrid('2026-12-04 11:00'), '[)'))$q$);
    PERFORM pg_temp.ok('Rango sin límite rechazado');
END $$;
ROLLBACK;

-- ---------------------------------------------------------------------------
-- Reservas idempotentes
-- ---------------------------------------------------------------------------

BEGIN;
DO $$ BEGIN
    PERFORM pg_temp.appt('mech-1', '2026-12-04 10:00', '2026-12-04 11:00', p_key => 'offer-1:slot-0');
    PERFORM pg_temp.expect_error('Clave repetida', '23505',
        $q$SELECT pg_temp.appt('mech-1', '2026-12-04 12:00', '2026-12-04 13:00',
                               p_key => 'offer-1:slot-0')$q$);
    PERFORM pg_temp.ok('Clave repetida');
END $$;
ROLLBACK;

BEGIN;
DO $$ BEGIN
    PERFORM pg_temp.appt('mech-1', '2026-12-04 10:00', '2026-12-04 11:00');
    PERFORM pg_temp.appt('mech-1', '2026-12-04 12:00', '2026-12-04 13:00');
    PERFORM pg_temp.check((SELECT count(*) FROM appointments WHERE idempotency_key IS NULL) = 2,
        'Citas sin clave');
    PERFORM pg_temp.ok('Citas sin clave');
END $$;
ROLLBACK;

BEGIN;
DO $$ BEGIN
    PERFORM pg_temp.appt('mech-1', '2026-12-04 10:00', '2026-12-04 11:00', p_key => 'offer-1:slot-0');
    UPDATE appointments SET status = 'cancelled' WHERE idempotency_key = 'offer-1:slot-0';
    PERFORM pg_temp.expect_error('Clave reutilizada tras cancelar', '23505',
        $q$SELECT pg_temp.appt('mech-1', '2026-12-04 12:00', '2026-12-04 13:00',
                               p_key => 'offer-1:slot-0')$q$);
    PERFORM pg_temp.ok('Clave reutilizada tras cancelar');
END $$;
ROLLBACK;

-- ---------------------------------------------------------------------------
-- Horario semanal válido
-- ---------------------------------------------------------------------------

BEGIN;
DO $$ BEGIN
    PERFORM pg_temp.expect_error('Día fuera de rango', '23514',
        $q$INSERT INTO working_hours (mechanic_id, weekday, start_time, end_time)
           VALUES (pg_temp.mech('mech-1'), 7, '09:00', '14:00')$q$);
    PERFORM pg_temp.ok('Día fuera de rango');
END $$;
ROLLBACK;

BEGIN;
DO $$ BEGIN
    PERFORM pg_temp.expect_error('Inicio no anterior al fin', '23514',
        $q$INSERT INTO working_hours (mechanic_id, weekday, start_time, end_time)
           VALUES (pg_temp.mech('mech-1'), 0, '14:00', '09:00')$q$,
        $q$INSERT INTO working_hours (mechanic_id, weekday, start_time, end_time)
           VALUES (pg_temp.mech('mech-1'), 0, '09:00', '09:00')$q$);
    PERFORM pg_temp.ok('Inicio no anterior al fin');
END $$;
ROLLBACK;

BEGIN;
DO $$ BEGIN
    INSERT INTO working_hours (mechanic_id, weekday, start_time, end_time)
    VALUES (pg_temp.mech('mech-1'), 0, '09:15', '13:45');
    PERFORM pg_temp.ok('Franja en cuartos de hora');
END $$;
ROLLBACK;

BEGIN;
DO $$ BEGIN
    PERFORM pg_temp.expect_error('Inicio fuera de un cuarto de hora', '23514',
        $q$INSERT INTO working_hours (mechanic_id, weekday, start_time, end_time)
           VALUES (pg_temp.mech('mech-1'), 0, '09:10', '14:00')$q$);
    PERFORM pg_temp.ok('Inicio fuera de un cuarto de hora');
END $$;
ROLLBACK;

BEGIN;
DO $$ BEGIN
    PERFORM pg_temp.expect_error('Fin con segundos', '23514',
        $q$INSERT INTO working_hours (mechanic_id, weekday, start_time, end_time)
           VALUES (pg_temp.mech('mech-1'), 0, '09:00', '14:00:30')$q$);
    PERFORM pg_temp.ok('Fin con segundos');
END $$;
ROLLBACK;

BEGIN;
DO $$ BEGIN
    INSERT INTO working_hours (mechanic_id, weekday, start_time, end_time)
    VALUES (pg_temp.mech('mech-1'), 0, '09:00', '14:00');
    PERFORM pg_temp.expect_error('Franjas que se pisan', '23P01',
        $q$INSERT INTO working_hours (mechanic_id, weekday, start_time, end_time)
           VALUES (pg_temp.mech('mech-1'), 0, '13:15', '15:00')$q$);
    PERFORM pg_temp.ok('Franjas que se pisan');
END $$;
ROLLBACK;

BEGIN;
DO $$ BEGIN
    INSERT INTO working_hours (mechanic_id, weekday, start_time, end_time) VALUES
        (pg_temp.mech('mech-1'), 0, '09:00', '14:00'),
        (pg_temp.mech('mech-1'), 0, '14:00', '16:00');
    PERFORM pg_temp.ok('Franjas contiguas');
END $$;
ROLLBACK;

BEGIN;
DO $$ BEGIN
    INSERT INTO working_hours (mechanic_id, weekday, start_time, end_time) VALUES
        (pg_temp.mech('mech-1'), 0, '09:00', '14:00'),
        (pg_temp.mech('mech-1'), 1, '09:00', '14:00'),
        (pg_temp.mech('mech-2'), 0, '09:00', '14:00');
    PERFORM pg_temp.ok('Otro día u otro mecánico');
END $$;
ROLLBACK;

-- ---------------------------------------------------------------------------
-- Duración de los servicios (los datos base ya cargan los 12 servicios del catálogo)
-- ---------------------------------------------------------------------------

BEGIN;
DO $$ BEGIN
    DELETE FROM service_types WHERE code = 'other';
    INSERT INTO service_types (code, name, duration_minutes) VALUES ('other', 'Otros', NULL);
    PERFORM pg_temp.ok('other sin duración');
END $$;
ROLLBACK;

BEGIN;
DO $$ BEGIN
    DELETE FROM service_types WHERE code = 'other';
    PERFORM pg_temp.expect_error('other con duración', '23514',
        $q$INSERT INTO service_types (code, name, duration_minutes) VALUES ('other', 'Otros', 60)$q$);
    PERFORM pg_temp.ok('other con duración');
END $$;
ROLLBACK;

BEGIN;
DO $$ BEGIN
    DELETE FROM service_types WHERE code = 'brakes';
    PERFORM pg_temp.expect_error('Servicio sin duración', '23514',
        $q$INSERT INTO service_types (code, name, duration_minutes) VALUES ('brakes', 'Frenos', NULL)$q$);
    PERFORM pg_temp.ok('Servicio sin duración');
END $$;
ROLLBACK;

BEGIN;
DO $$ BEGIN
    DELETE FROM service_types WHERE code = 'brakes';
    PERFORM pg_temp.expect_error('Duración no múltiplo de 30', '23514',
        $q$INSERT INTO service_types (code, name, duration_minutes) VALUES ('brakes', 'Frenos', 45)$q$,
        $q$INSERT INTO service_types (code, name, duration_minutes) VALUES ('brakes', 'Frenos', 0)$q$);
    PERFORM pg_temp.ok('Duración no múltiplo de 30');
END $$;
ROLLBACK;

-- ---------------------------------------------------------------------------
-- Listas cerradas alineadas con el dominio
-- (los valores repiten los enums de src/tallerbot/domain/enums.py: revisión manual, tarea 3.2)
-- ---------------------------------------------------------------------------

BEGIN;
DO $$
DECLARE
    v_value text;
    v_n     integer := 0;
BEGIN
    -- Los 12 códigos de servicio ya entraron con los datos base.
    PERFORM pg_temp.check((SELECT count(*) FROM service_types) = 12, 'Valores válidos aceptados');
    FOREACH v_value IN ARRAY ARRAY['confirmed', 'cancelled'] LOOP
        v_n := v_n + 1;
        PERFORM pg_temp.appt('mech-1', format('2026-12-0%s 10:00', v_n), format('2026-12-0%s 11:00', v_n),
                             p_status => v_value);
    END LOOP;
    FOREACH v_value IN ARRAY ARRAY['low', 'medium', 'high', 'critical'] LOOP
        v_n := v_n + 1;
        PERFORM pg_temp.appt('mech-1', format('2026-12-0%s 10:00', v_n), format('2026-12-0%s 11:00', v_n),
                             p_urgency => v_value);
    END LOOP;
    FOREACH v_value IN ARRAY ARRAY['low', 'medium', 'high', 'critical'] LOOP
        INSERT INTO booking_offers (customer_id, chat_id, service_type, urgency, slots, expires_at)
        VALUES (pg_temp.cust('cust-1'), 'cust-1', 'brakes', v_value, '[]', pg_temp.at_madrid('2026-12-04 10:15'));
        INSERT INTO messages (channel, chat_id, direction, external_id, text, urgency)
        VALUES ('telegram', 'cust-1', 'in', 'u-' || v_value, 'Hola', v_value);
    END LOOP;
    FOREACH v_value IN ARRAY ARRAY['book_appointment', 'check_appointment', 'reschedule_appointment',
        'cancel_appointment', 'technical_question', 'quote_request', 'vehicle_status',
        'workshop_info', 'complaint', 'greeting', 'other'] LOOP
        INSERT INTO messages (channel, chat_id, direction, external_id, text, intent)
        VALUES ('telegram', 'cust-1', 'in', 'i-' || v_value, 'Hola', v_value);
    END LOOP;
    INSERT INTO messages (channel, chat_id, direction, external_id, text)
    VALUES ('telegram', 'cust-1', 'out', 'o-1', 'Hola');
    INSERT INTO inbound_events (channel, event_id, status) VALUES ('telegram', 'e-1', 'received');
    PERFORM pg_temp.ok('Valores válidos aceptados');
END $$;
ROLLBACK;

BEGIN;
DO $$ BEGIN
    PERFORM pg_temp.expect_error('Valor fuera de la lista', '23514',
        $q$SELECT pg_temp.appt('mech-1', '2026-12-04 10:00', '2026-12-04 11:00', p_status => 'completed')$q$,
        $q$INSERT INTO appointments (mechanic_id, customer_id, service_type, period, urgency)
           VALUES (pg_temp.mech('mech-1'), pg_temp.cust('cust-1'), 'brakes',
                   pg_temp.p('2026-12-04 10:00', '2026-12-04 11:00'), 'urgent')$q$,
        $q$INSERT INTO messages (channel, chat_id, direction, external_id, text)
           VALUES ('whatsapp', 'cust-1', 'in', 'x-1', 'Hola')$q$,
        $q$INSERT INTO messages (channel, chat_id, direction, external_id, text)
           VALUES ('telegram', 'cust-1', 'both', 'x-2', 'Hola')$q$,
        $q$INSERT INTO service_types (code, name, duration_minutes) VALUES ('painting', 'Pintura', 60)$q$);
    PERFORM pg_temp.ok('Valor fuera de la lista');
END $$;
ROLLBACK;

BEGIN;
DO $$ BEGIN
    PERFORM pg_temp.expect_error('Forma no normalizada', '23514',
        $q$INSERT INTO appointments (mechanic_id, customer_id, service_type, period, urgency)
           VALUES (pg_temp.mech('mech-1'), pg_temp.cust('cust-1'), 'brakes',
                   pg_temp.p('2026-12-04 10:00', '2026-12-04 11:00'), 'HIGH')$q$,
        $q$SELECT pg_temp.appt('mech-1', '2026-12-04 10:00', '2026-12-04 11:00', p_status => ' confirmed ')$q$);
    PERFORM pg_temp.ok('Forma no normalizada');
END $$;
ROLLBACK;

-- ---------------------------------------------------------------------------
-- Identidades únicas
-- ---------------------------------------------------------------------------

BEGIN;
DO $$ BEGIN
    PERFORM pg_temp.expect_error('Chat repetido', '23505',
        $q$INSERT INTO customers (name, telegram_chat_id) VALUES ('Otro cliente', 'cust-1')$q$,
        $q$INSERT INTO mechanics (name, telegram_chat_id) VALUES ('Otro mecánico', 'mech-1')$q$);
    PERFORM pg_temp.ok('Chat repetido');
END $$;
ROLLBACK;

BEGIN;
DO $$ BEGIN
    PERFORM pg_temp.expect_error('Chat ausente', '23502',
        $q$INSERT INTO customers (name) VALUES ('Sin chat')$q$,
        $q$INSERT INTO mechanics (name) VALUES ('Sin chat')$q$);
    PERFORM pg_temp.ok('Chat ausente');
END $$;
ROLLBACK;

BEGIN;
DO $$ BEGIN
    PERFORM pg_temp.expect_error('Matrícula repetida', '23505',
        $q$INSERT INTO vehicles (customer_id, plate) VALUES (pg_temp.cust('cust-2'), '1234BCD')$q$);
    PERFORM pg_temp.ok('Matrícula repetida');
END $$;
ROLLBACK;

BEGIN;
DO $$ BEGIN
    INSERT INTO mechanics (name, telegram_chat_id) VALUES ('Mecánico Tres', 'shared-1');
    INSERT INTO customers (name, telegram_chat_id) VALUES ('Cliente Tres', 'shared-1');
    PERFORM pg_temp.ok('Mismo chat como mecánico y cliente');
END $$;
ROLLBACK;

-- ---------------------------------------------------------------------------
-- Integridad referencial sin borrados en cascada (id 0: nunca existe con IDENTITY)
-- ---------------------------------------------------------------------------

BEGIN;
DO $$ BEGIN
    PERFORM pg_temp.expect_error('Referencia inexistente', '23503',
        $q$INSERT INTO appointments (mechanic_id, customer_id, service_type, period, urgency)
           VALUES (0, pg_temp.cust('cust-1'), 'brakes', pg_temp.p('2026-12-04 10:00', '2026-12-04 11:00'), 'low')$q$,
        $q$INSERT INTO appointments (mechanic_id, customer_id, service_type, period, urgency)
           VALUES (pg_temp.mech('mech-1'), 0, 'brakes', pg_temp.p('2026-12-04 10:00', '2026-12-04 11:00'), 'low')$q$,
        $q$SELECT pg_temp.appt('mech-1', '2026-12-04 10:00', '2026-12-04 11:00', p_service => 'painting')$q$);
    PERFORM pg_temp.ok('Referencia inexistente');
END $$;
ROLLBACK;

BEGIN;
DO $$ BEGIN
    PERFORM pg_temp.expect_error('Referencia inexistente en otras tablas', '23503',
        $q$INSERT INTO vehicles (customer_id, plate) VALUES (0, '5678FGH')$q$,
        $q$INSERT INTO working_hours (mechanic_id, weekday, start_time, end_time) VALUES (0, 0, '09:00', '14:00')$q$,
        $q$INSERT INTO agenda_blocks (mechanic_id, period) VALUES (0, pg_temp.p('2026-12-04 10:00', '2026-12-04 11:00'))$q$,
        $q$INSERT INTO booking_offers (customer_id, chat_id, service_type, urgency, slots, expires_at)
           VALUES (0, 'cust-1', 'brakes', 'low', '[]', pg_temp.at_madrid('2026-12-04 10:15'))$q$,
        $q$INSERT INTO booking_offers (customer_id, chat_id, service_type, urgency, slots, expires_at)
           VALUES (pg_temp.cust('cust-1'), 'cust-1', 'painting', 'low', '[]', pg_temp.at_madrid('2026-12-04 10:15'))$q$);
    PERFORM pg_temp.ok('Referencia inexistente en otras tablas');
END $$;
ROLLBACK;

BEGIN;
DO $$ BEGIN
    -- cust-2 no tiene vehículo: el rechazo solo puede venir de la clave foránea de appointments.
    PERFORM pg_temp.appt('mech-1', '2026-12-04 10:00', '2026-12-04 11:00', p_cust => 'cust-2');
    PERFORM pg_temp.expect_error('Borrar un cliente con citas', '23503',
        $q$DELETE FROM customers WHERE telegram_chat_id = 'cust-2'$q$);
    PERFORM pg_temp.check((SELECT count(*) FROM appointments) = 1, 'Borrar un cliente con citas',
        '(la cita debería seguir existiendo)');
    PERFORM pg_temp.ok('Borrar un cliente con citas');
END $$;
ROLLBACK;

-- ---------------------------------------------------------------------------
-- Mensajes sin duplicados
-- ---------------------------------------------------------------------------

BEGIN;
DO $$ BEGIN
    PERFORM pg_temp.expect_error('Texto fuera de rango', '23514',
        $q$INSERT INTO messages (channel, chat_id, direction, external_id, text)
           VALUES ('telegram', 'cust-1', 'in', 't-1', '')$q$,
        $q$INSERT INTO messages (channel, chat_id, direction, external_id, text)
           VALUES ('telegram', 'cust-1', 'in', 't-2', repeat('x', 2001))$q$);
    INSERT INTO messages (channel, chat_id, direction, external_id, text)
    VALUES ('telegram', 'cust-1', 'in', 't-3', repeat('x', 2000));
    PERFORM pg_temp.ok('Texto fuera de rango');
END $$;
ROLLBACK;

BEGIN;
DO $$ BEGIN
    INSERT INTO messages (channel, chat_id, direction, external_id, text)
    VALUES ('telegram', 'cust-1', 'in', '100', 'Hola');
    PERFORM pg_temp.expect_error('Mensaje repetido', '23505',
        $q$INSERT INTO messages (channel, chat_id, direction, external_id, text)
           VALUES ('telegram', 'cust-1', 'in', '100', 'Hola otra vez')$q$);
    PERFORM pg_temp.ok('Mensaje repetido');
END $$;
ROLLBACK;

BEGIN;
DO $$ BEGIN
    INSERT INTO messages (channel, chat_id, direction, external_id, text)
    VALUES ('telegram', 'cust-1', 'in', '100', 'Hola'),
           ('telegram', 'cust-1', 'out', '100', 'Buenas');
    PERFORM pg_temp.ok('Mismo identificador en las dos direcciones');
END $$;
ROLLBACK;

-- ---------------------------------------------------------------------------
-- Eventos entrantes deduplicados
-- ---------------------------------------------------------------------------

BEGIN;
DO $$ BEGIN
    INSERT INTO inbound_events (channel, event_id, status) VALUES ('telegram', '123', 'received');
    PERFORM pg_temp.expect_error('Evento repetido', '23505',
        $q$INSERT INTO inbound_events (channel, event_id, status) VALUES ('telegram', '123', 'received')$q$);
    PERFORM pg_temp.ok('Evento repetido');
END $$;
ROLLBACK;

-- ---------------------------------------------------------------------------
-- Ofertas identificadas por UUID
-- ---------------------------------------------------------------------------

BEGIN;
DO $$
DECLARE
    v_id       uuid;
    v_consumed timestamptz;
BEGIN
    INSERT INTO booking_offers (customer_id, chat_id, service_type, urgency, slots, expires_at)
    VALUES (pg_temp.cust('cust-1'), 'cust-1', 'brakes', 'medium',
            '[{"start": "2026-12-04T10:00:00+01:00", "duration_minutes": 90}]',
            pg_temp.at_madrid('2026-12-04 09:15'))
    RETURNING id, consumed_at INTO v_id, v_consumed;
    PERFORM pg_temp.check(v_id IS NOT NULL AND v_consumed IS NULL, 'Identificador generado');
    PERFORM pg_temp.ok('Identificador generado');
END $$;
ROLLBACK;

BEGIN;
DO $$ BEGIN
    PERFORM pg_temp.expect_error('Oferta sin caducidad', '23502',
        $q$INSERT INTO booking_offers (customer_id, chat_id, service_type, urgency, slots)
           VALUES (pg_temp.cust('cust-1'), 'cust-1', 'brakes', 'low', '[]')$q$);
    PERFORM pg_temp.ok('Oferta sin caducidad');
END $$;
ROLLBACK;

BEGIN;
DO $$ BEGIN
    PERFORM pg_temp.expect_error('Campo obligatorio ausente', '23502',
        $q$INSERT INTO booking_offers (chat_id, service_type, urgency, slots, expires_at)
           VALUES ('cust-1', 'brakes', 'low', '[]', pg_temp.at_madrid('2026-12-04 10:15'))$q$,
        $q$INSERT INTO booking_offers (customer_id, service_type, urgency, slots, expires_at)
           VALUES (pg_temp.cust('cust-1'), 'brakes', 'low', '[]', pg_temp.at_madrid('2026-12-04 10:15'))$q$,
        $q$INSERT INTO booking_offers (customer_id, chat_id, urgency, slots, expires_at)
           VALUES (pg_temp.cust('cust-1'), 'cust-1', 'low', '[]', pg_temp.at_madrid('2026-12-04 10:15'))$q$,
        $q$INSERT INTO booking_offers (customer_id, chat_id, service_type, slots, expires_at)
           VALUES (pg_temp.cust('cust-1'), 'cust-1', 'brakes', '[]', pg_temp.at_madrid('2026-12-04 10:15'))$q$,
        $q$INSERT INTO booking_offers (customer_id, chat_id, service_type, urgency, expires_at)
           VALUES (pg_temp.cust('cust-1'), 'cust-1', 'brakes', 'low', pg_temp.at_madrid('2026-12-04 10:15'))$q$);
    PERFORM pg_temp.ok('Campo obligatorio ausente');
END $$;
ROLLBACK;

-- ---------------------------------------------------------------------------
-- Consulta de periodos ocupados
-- ---------------------------------------------------------------------------

BEGIN;
DO $$ BEGIN
    -- El bloqueo empieza antes que la cita: sin el ORDER BY, UNION ALL daría primero la cita.
    INSERT INTO agenda_blocks (mechanic_id, period, reason)
    VALUES (pg_temp.mech('mech-1'), pg_temp.p('2026-12-07 09:30', '2026-12-07 10:30'), 'Formación');
    PERFORM pg_temp.appt('mech-1', '2026-12-07 11:00', '2026-12-07 12:00');
    PERFORM pg_temp.appt('mech-1', '2026-12-07 12:00', '2026-12-07 13:00', 'cancelled');
    PERFORM pg_temp.appt('mech-1', '2026-12-07 15:00', '2026-12-07 16:00');
    PERFORM pg_temp.check(
        ARRAY(SELECT kind || ' ' || period::text FROM busy_periods(pg_temp.mech('mech-1'),
              pg_temp.at_madrid('2026-12-07 09:00'), pg_temp.at_madrid('2026-12-07 14:00')))
        = ARRAY['block '       || pg_temp.p('2026-12-07 09:30', '2026-12-07 10:30')::text,
                'appointment ' || pg_temp.p('2026-12-07 11:00', '2026-12-07 12:00')::text],
        'Citas y bloqueos juntos');
    PERFORM pg_temp.ok('Citas y bloqueos juntos');
END $$;
ROLLBACK;

BEGIN;
DO $$ BEGIN
    -- mech-1 también tiene una cita: debe salir solo esa (no basta con «no devuelve nada»).
    PERFORM pg_temp.appt('mech-1', '2026-12-07 09:00', '2026-12-07 09:30');
    PERFORM pg_temp.appt('mech-2', '2026-12-07 10:00', '2026-12-07 11:00');
    INSERT INTO agenda_blocks (mechanic_id, period)
    VALUES (pg_temp.mech('mech-2'), pg_temp.p('2026-12-07 12:00', '2026-12-07 13:00'));
    PERFORM pg_temp.check(
        ARRAY(SELECT period FROM busy_periods(pg_temp.mech('mech-1'),
              pg_temp.at_madrid('2026-12-07 09:00'), pg_temp.at_madrid('2026-12-07 14:00')))
        = ARRAY[pg_temp.p('2026-12-07 09:00', '2026-12-07 09:30')],
        'Otro mecánico');
    PERFORM pg_temp.ok('Otro mecánico');
END $$;
ROLLBACK;

BEGIN;
DO $$ BEGIN
    PERFORM pg_temp.appt('mech-1', '2026-12-07 09:30', '2026-12-07 10:30');
    PERFORM pg_temp.check(
        ARRAY(SELECT period FROM busy_periods(pg_temp.mech('mech-1'),
              pg_temp.at_madrid('2026-12-07 10:00'), pg_temp.at_madrid('2026-12-07 12:00')))
        = ARRAY[pg_temp.p('2026-12-07 09:30', '2026-12-07 10:30')],
        'Periodo completo en el borde');
    PERFORM pg_temp.ok('Periodo completo en el borde');
END $$;
ROLLBACK;

BEGIN;
DO $$ BEGIN
    PERFORM pg_temp.appt('mech-1', '2026-12-07 09:00', '2026-12-07 10:00');
    PERFORM pg_temp.check(
        NOT EXISTS (SELECT 1 FROM busy_periods(pg_temp.mech('mech-1'),
                    pg_temp.at_madrid('2026-12-07 10:00'), pg_temp.at_madrid('2026-12-07 12:00'))),
        'Cita que termina donde empieza el intervalo');
    PERFORM pg_temp.ok('Cita que termina donde empieza el intervalo');
END $$;
ROLLBACK;

-- ---------------------------------------------------------------------------
-- Consulta de próximas citas de un cliente («ahora»: 4-dic-2026 12:00 en Madrid)
-- ---------------------------------------------------------------------------

BEGIN;
DO $$
DECLARE v_future bigint;
BEGIN
    PERFORM pg_temp.appt('mech-1', '2026-12-01 10:00', '2026-12-01 11:00');
    v_future := pg_temp.appt('mech-1', '2026-12-10 10:00', '2026-12-10 11:00');
    PERFORM pg_temp.appt('mech-1', '2026-12-11 10:00', '2026-12-11 11:00', 'cancelled');
    PERFORM pg_temp.check(
        ARRAY(SELECT appointment_id::text || ' ' || service_name
              FROM upcoming_appointments(pg_temp.cust('cust-1'), pg_temp.at_madrid('2026-12-04 12:00')))
        = ARRAY[v_future::text || ' Frenos'],
        'Solo futuras y confirmadas');
    PERFORM pg_temp.ok('Solo futuras y confirmadas');
END $$;
ROLLBACK;

BEGIN;
DO $$
DECLARE v_id bigint;
BEGIN
    v_id := pg_temp.appt('mech-1', '2026-12-04 12:00', '2026-12-04 13:00');
    PERFORM pg_temp.check(
        ARRAY(SELECT appointment_id
              FROM upcoming_appointments(pg_temp.cust('cust-1'), pg_temp.at_madrid('2026-12-04 12:00')))
        = ARRAY[v_id],
        'Cita que empieza ahora');
    PERFORM pg_temp.ok('Cita que empieza ahora');
END $$;
ROLLBACK;

-- ---------------------------------------------------------------------------
-- Consulta de citas de hoy en hora de Madrid
-- ---------------------------------------------------------------------------

-- 00:30 del día 4 en Madrid son las 23:30 UTC del día 3: en UTC caería «ayer».
-- Se prueba con dos «ahora»: 12:00 y 00:15 del día 4 en Madrid. El segundo es aún día 3 en UTC
-- y en New York (la zona de la sesión), así que también exige el AT TIME ZONE sobre p_now.
BEGIN;
DO $$
DECLARE v_today bigint;
BEGIN
    v_today := pg_temp.appt('mech-1', '2026-12-04 00:30', '2026-12-04 01:30');
    PERFORM pg_temp.appt('mech-1', '2026-12-05 00:30', '2026-12-05 01:30');
    PERFORM pg_temp.check(
        ARRAY(SELECT appointment_id FROM todays_appointments(pg_temp.at_madrid('2026-12-04 12:00')))
        = ARRAY[v_today],
        'Borde del día en Madrid', '(ahora: 12:00)');
    PERFORM pg_temp.check(
        ARRAY(SELECT appointment_id FROM todays_appointments(pg_temp.at_madrid('2026-12-04 00:15')))
        = ARRAY[v_today],
        'Borde del día en Madrid', '(ahora: 00:15)');
    PERFORM pg_temp.ok('Borde del día en Madrid');
END $$;
ROLLBACK;

BEGIN;
DO $$ BEGIN
    PERFORM pg_temp.appt('mech-1', '2026-12-04 10:00', '2026-12-04 11:00');
    PERFORM pg_temp.appt('mech-2', '2026-12-04 10:00', '2026-12-04 11:00', p_plate => '1234BCD');
    PERFORM pg_temp.check(
        ARRAY(SELECT coalesce(plate, '(sin vehículo)') || ' ' || customer_name
              FROM todays_appointments(pg_temp.at_madrid('2026-12-04 12:00')) ORDER BY plate NULLS FIRST)
        = ARRAY['(sin vehículo) Cliente Uno', '1234BCD Cliente Uno'],
        'Cita sin vehículo');
    PERFORM pg_temp.ok('Cita sin vehículo');
END $$;
ROLLBACK;

BEGIN;
DO $$
DECLARE v_confirmed bigint;
BEGIN
    PERFORM pg_temp.appt('mech-1', '2026-12-04 09:00', '2026-12-04 10:00', 'cancelled');
    v_confirmed := pg_temp.appt('mech-1', '2026-12-04 10:00', '2026-12-04 11:00');
    PERFORM pg_temp.check(
        ARRAY(SELECT appointment_id FROM todays_appointments(pg_temp.at_madrid('2026-12-04 12:00')))
        = ARRAY[v_confirmed],
        'Cancelada no aparece');
    PERFORM pg_temp.ok('Cancelada no aparece');
END $$;
ROLLBACK;

BEGIN;
DO $$
DECLARE v_late bigint; v_early bigint;
BEGIN
    v_late := pg_temp.appt('mech-1', '2026-12-04 11:00', '2026-12-04 12:00');
    v_early := pg_temp.appt('mech-1', '2026-12-04 09:00', '2026-12-04 10:00');
    PERFORM pg_temp.check(
        ARRAY(SELECT appointment_id FROM todays_appointments(pg_temp.at_madrid('2026-12-04 12:00')))
        = ARRAY[v_early, v_late],
        'Ordenadas por hora');
    PERFORM pg_temp.ok('Ordenadas por hora');
END $$;
ROLLBACK;

-- 28-mar-2027: 01:00-01:30 es hora de invierno (UTC+1) y 03:30 de verano (UTC+2).
-- Se evita 02:00-02:59, que ese día no existe en Madrid.
BEGIN;
DO $$
DECLARE v_before bigint; v_after bigint;
BEGIN
    v_after := pg_temp.appt('mech-1', '2027-03-28 03:30', '2027-03-28 04:30');
    v_before := pg_temp.appt('mech-1', '2027-03-28 01:00', '2027-03-28 01:30');
    PERFORM pg_temp.check(
        ARRAY(SELECT appointment_id FROM todays_appointments(pg_temp.at_madrid('2027-03-28 20:00')))
        = ARRAY[v_before, v_after],
        'Día del cambio de hora');
    PERFORM pg_temp.ok('Día del cambio de hora');
END $$;
ROLLBACK;
