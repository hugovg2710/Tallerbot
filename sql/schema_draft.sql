-- Borrador del esquema de la fase 1 en SQL puro (sesión 2, apartado 2.8 de la guía).
-- En la sesión 3 se traduce a modelos SQLAlchemy y a la migración inicial de Alembic.
--
-- Convenciones (openspec/changes/database-schema/design.md):
-- - Instantes en timestamptz; horario semanal en time (hora de reloj); cierres en date.
-- - Intervalos semiabiertos [) en tstzrange.
-- - Listas cerradas con CHECK ... IN (...), con los valores de src/tallerbot/domain/enums.py.
-- - Claves foráneas con ON DELETE RESTRICT: las citas y las ofertas son historial.
-- - Restricciones con nombre <tabla>_<regla>.

CREATE EXTENSION IF NOT EXISTS btree_gist;   -- permite usar = sobre bigint en un índice GiST

-- ---------------------------------------------------------------------------
-- Mecánicos y su disponibilidad
-- ---------------------------------------------------------------------------

CREATE TABLE mechanics (
    id               bigint  GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name             text    NOT NULL,
    telegram_chat_id text    NOT NULL,
    active           boolean NOT NULL DEFAULT true,
    CONSTRAINT mechanics_telegram_chat_id_key UNIQUE (telegram_chat_id)
);

-- Horario semanal: hora de reloj (time), no instantes. Se convierte a instantes día a día,
-- porque el desfase con UTC cambia en marzo y en octubre.
CREATE TABLE working_hours (
    id          bigint   GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    mechanic_id bigint   NOT NULL REFERENCES mechanics (id) ON DELETE RESTRICT,
    weekday     smallint NOT NULL,
    start_time  time     NOT NULL,
    end_time    time     NOT NULL,
    CONSTRAINT working_hours_weekday_valid CHECK (weekday BETWEEN 0 AND 6),   -- 0 = lunes
    CONSTRAINT working_hours_order CHECK (start_time < end_time),
    -- Apertura y cierre en un cuarto de hora y sin segundos (900 s = 15 min), para que las horas
    -- ofrecidas empiecen en :00, :15, :30 o :45.
    CONSTRAINT working_hours_quarter_hour CHECK (EXTRACT(epoch FROM start_time) % 900 = 0 AND EXTRACT(epoch FROM end_time) % 900 = 0),
    -- Un mecánico no tiene dos franjas del mismo día que se pisen. No hay rangos de horas, así que
    -- cada franja se lleva a una fecha fija; '[)' admite franjas contiguas (9:00-14:00 y 14:00-16:00).
    CONSTRAINT working_hours_no_overlap EXCLUDE USING gist (
        mechanic_id WITH =,
        weekday WITH =,
        tsrange(DATE '2000-01-03' + start_time, DATE '2000-01-03' + end_time, '[)') WITH &&
    )
);

-- Día en que el taller cierra entero (festivos): una fecha de calendario, no un instante.
CREATE TABLE workshop_closures (
    day    date PRIMARY KEY,
    reason text
);

-- Periodo concreto en el que un mecánico no atiende (formación, vacaciones).
CREATE TABLE agenda_blocks (
    id          bigint    GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    mechanic_id bigint    NOT NULL REFERENCES mechanics (id) ON DELETE RESTRICT,
    period      tstzrange NOT NULL,
    reason      text,
    -- Rango acotado: *_inf rechaza tstzrange(x, NULL) ([x,), sin fin, que no «incluye» un fin
    -- que no tiene) e isfinite rechaza 'infinity', que para PostgreSQL es un valor, no la falta
    -- de límite. Cualquiera de los dos bloquearía al mecánico para siempre.
    CONSTRAINT agenda_blocks_period_valid
        CHECK (NOT isempty(period) AND NOT lower_inf(period) AND NOT upper_inf(period)
               AND isfinite(lower(period)) AND isfinite(upper(period))
               AND lower_inc(period) AND NOT upper_inc(period))
);

-- ---------------------------------------------------------------------------
-- Catálogo, clientes y vehículos
-- ---------------------------------------------------------------------------

-- Solo «other» va sin duración: la decide el mecánico al proponer la cita (SERVICE_CATALOG).
-- El IS NOT NULL es necesario: sin él, «duration_minutes > 0» con NULL da NULL y el CHECK pasaría.
CREATE TABLE service_types (
    code             text    PRIMARY KEY,
    name             text    NOT NULL,
    duration_minutes integer,
    CONSTRAINT service_types_code_valid CHECK (code IN (
        'oil_change', 'maintenance', 'brakes', 'tyres', 'diagnosis', 'electrical',
        'air_conditioning', 'spark_plugs', 'suspension', 'wheel_alignment', 'pre_itv', 'other')),
    CONSTRAINT service_types_duration_valid CHECK (
        (code = 'other' AND duration_minutes IS NULL)
        OR (code <> 'other' AND duration_minutes IS NOT NULL
            AND duration_minutes > 0 AND duration_minutes % 30 = 0))
);

CREATE TABLE customers (
    id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name             text   NOT NULL,
    telegram_chat_id text   NOT NULL,
    phone            text,
    created_at       timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT customers_telegram_chat_id_key UNIQUE (telegram_chat_id)
);

CREATE TABLE vehicles (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id bigint NOT NULL REFERENCES customers (id) ON DELETE RESTRICT,
    plate       text   NOT NULL,
    make        text,
    model       text,
    CONSTRAINT vehicles_plate_key UNIQUE (plate)
);

-- ---------------------------------------------------------------------------
-- Citas: la exclusión impide solapes aunque dos peticiones lleguen a la vez
-- ---------------------------------------------------------------------------

CREATE TABLE appointments (
    id              bigint    GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    mechanic_id     bigint    NOT NULL REFERENCES mechanics (id) ON DELETE RESTRICT,
    customer_id     bigint    NOT NULL REFERENCES customers (id) ON DELETE RESTRICT,
    vehicle_id      bigint    REFERENCES vehicles (id) ON DELETE RESTRICT,
    service_type    text      NOT NULL REFERENCES service_types (code) ON DELETE RESTRICT,
    period          tstzrange NOT NULL,
    status          text      NOT NULL DEFAULT 'confirmed',
    urgency         text      NOT NULL,
    summary         text,
    idempotency_key text,
    created_at      timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT appointments_status_valid CHECK (status IN ('confirmed', 'cancelled')),
    CONSTRAINT appointments_urgency_valid CHECK (urgency IN ('low', 'medium', 'high', 'critical')),
    CONSTRAINT appointments_idempotency_key_key UNIQUE (idempotency_key),
    CONSTRAINT appointments_period_valid   -- acotado, no vacío y [): ver agenda_blocks
        CHECK (NOT isempty(period) AND NOT lower_inf(period) AND NOT upper_inf(period)
               AND isfinite(lower(period)) AND isfinite(upper(period))
               AND lower_inc(period) AND NOT upper_inc(period)),
    CONSTRAINT appointments_no_overlap
        EXCLUDE USING gist (mechanic_id WITH =, period WITH &&)
        WHERE (status = 'confirmed')
);

-- ---------------------------------------------------------------------------
-- Ofertas de huecos: lo único que el cliente puede convertir en cita
-- ---------------------------------------------------------------------------

-- uuid y no bigint: el id viajará en los botones y no debe poder adivinarse ni enumerarse.
CREATE TABLE booking_offers (
    id           uuid   PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_id  bigint NOT NULL REFERENCES customers (id) ON DELETE RESTRICT,
    chat_id      text   NOT NULL,
    service_type text   NOT NULL REFERENCES service_types (code) ON DELETE RESTRICT,
    urgency      text   NOT NULL,
    slots        jsonb  NOT NULL,
    expires_at   timestamptz NOT NULL,
    consumed_at  timestamptz,
    created_at   timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT booking_offers_urgency_valid CHECK (urgency IN ('low', 'medium', 'high', 'critical'))
);

-- ---------------------------------------------------------------------------
-- Mensajes y deduplicación de eventos entrantes
-- ---------------------------------------------------------------------------

-- Entrantes y salientes enviados con éxito (con el id que devuelve el canal).
-- Las pulsaciones de botón no van aquí: las registra inbound_events.
CREATE TABLE messages (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    channel     text   NOT NULL,
    chat_id     text   NOT NULL,
    direction   text   NOT NULL,
    external_id text   NOT NULL,
    text        text   NOT NULL,
    intent      text,
    urgency     text,
    created_at  timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT messages_channel_valid CHECK (channel IN ('telegram')),
    CONSTRAINT messages_direction_valid CHECK (direction IN ('in', 'out')),
    CONSTRAINT messages_text_length CHECK (char_length(text) BETWEEN 1 AND 2000),
    CONSTRAINT messages_intent_valid CHECK (intent IN (
        'book_appointment', 'check_appointment', 'reschedule_appointment', 'cancel_appointment',
        'technical_question', 'quote_request', 'vehicle_status', 'workshop_info', 'complaint',
        'greeting', 'other')),
    CONSTRAINT messages_urgency_valid CHECK (urgency IN ('low', 'medium', 'high', 'critical')),
    CONSTRAINT messages_channel_direction_external_id_key UNIQUE (channel, direction, external_id)
);

-- La clave primaria (channel, event_id) es la deduplicación: el mismo evento no entra dos veces.
-- status es texto libre hasta que la sesión 11 defina sus valores.
CREATE TABLE inbound_events (
    channel      text NOT NULL,
    event_id     text NOT NULL,
    status       text NOT NULL,
    received_at  timestamptz NOT NULL DEFAULT now(),
    processed_at timestamptz,
    error        text,
    CONSTRAINT inbound_events_pkey PRIMARY KEY (channel, event_id),
    CONSTRAINT inbound_events_channel_valid CHECK (channel IN ('telegram'))
);
