"""initial schema

Revision ID: 3e273b52b09f
Revises: none
Create Date: 2026-12-02 12:11:37.063100

Generated with --autogenerate and corrected by hand against sql/schema_draft.sql.
The closed lists are literal on purpose: a migration is a snapshot and must not
change when a domain enum does.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "3e273b52b09f"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the 11 tables."""
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")  # needed by appointments_no_overlap
    op.create_table(
        "customers",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("telegram_chat_id", sa.Text(), nullable=False),
        sa.Column("phone", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("telegram_chat_id", name="customers_telegram_chat_id_key"),
    )
    op.create_table(
        "inbound_events",
        sa.Column("channel", sa.Text(), nullable=False),
        sa.Column("event_id", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.CheckConstraint("channel IN ('telegram')", name="inbound_events_channel_valid"),
        sa.PrimaryKeyConstraint("channel", "event_id"),
    )
    op.create_table(
        "mechanics",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("telegram_chat_id", sa.Text(), nullable=False),
        sa.Column("active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("telegram_chat_id", name="mechanics_telegram_chat_id_key"),
    )
    op.create_table(
        "messages",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("channel", sa.Text(), nullable=False),
        sa.Column("chat_id", sa.Text(), nullable=False),
        sa.Column("direction", sa.Text(), nullable=False),
        sa.Column("external_id", sa.Text(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("intent", sa.Text(), nullable=True),
        sa.Column("urgency", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("channel IN ('telegram')", name="messages_channel_valid"),
        sa.CheckConstraint("direction IN ('in', 'out')", name="messages_direction_valid"),
        sa.CheckConstraint("intent IN ('book_appointment', 'check_appointment', 'reschedule_appointment', 'cancel_appointment', 'technical_question', 'quote_request', 'vehicle_status', 'workshop_info', 'complaint', 'greeting', 'other')", name="messages_intent_valid"),
        sa.CheckConstraint("urgency IN ('low', 'medium', 'high', 'critical')", name="messages_urgency_valid"),
        sa.CheckConstraint("char_length(text) BETWEEN 1 AND 2000", name="messages_text_length"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("channel", "direction", "external_id", name="messages_channel_direction_external_id_key"),
    )
    op.create_table(
        "service_types",
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=True),
        sa.CheckConstraint("(code = 'other' AND duration_minutes IS NULL) OR (code <> 'other' AND duration_minutes IS NOT NULL AND duration_minutes > 0 AND duration_minutes % 30 = 0)", name="service_types_duration_valid"),
        sa.CheckConstraint("code IN ('oil_change', 'maintenance', 'brakes', 'tyres', 'diagnosis', 'electrical', 'air_conditioning', 'spark_plugs', 'suspension', 'wheel_alignment', 'pre_itv', 'other')", name="service_types_code_valid"),
        sa.PrimaryKeyConstraint("code"),
    )
    op.create_table("workshop_closures", sa.Column("day", sa.Date(), nullable=False), sa.Column("reason", sa.Text(), nullable=True), sa.PrimaryKeyConstraint("day"))
    op.create_table(
        "agenda_blocks",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("mechanic_id", sa.BigInteger(), nullable=False),
        sa.Column("period", postgresql.TSTZRANGE(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.CheckConstraint("NOT isempty(period) AND NOT lower_inf(period) AND NOT upper_inf(period) AND isfinite(lower(period)) AND isfinite(upper(period)) AND lower_inc(period) AND NOT upper_inc(period)", name="agenda_blocks_period_valid"),
        sa.ForeignKeyConstraint(["mechanic_id"], ["mechanics.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "booking_offers",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("customer_id", sa.BigInteger(), nullable=False),
        sa.Column("chat_id", sa.Text(), nullable=False),
        sa.Column("service_type", sa.Text(), nullable=False),
        sa.Column("urgency", sa.Text(), nullable=False),
        sa.Column("slots", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("urgency IN ('low', 'medium', 'high', 'critical')", name="booking_offers_urgency_valid"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["service_type"], ["service_types.code"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "vehicles",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("customer_id", sa.BigInteger(), nullable=False),
        sa.Column("plate", sa.Text(), nullable=False),
        sa.Column("make", sa.Text(), nullable=True),
        sa.Column("model", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("plate", name="vehicles_plate_key"),
    )
    op.create_table(
        "working_hours",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("mechanic_id", sa.BigInteger(), nullable=False),
        sa.Column("weekday", sa.SmallInteger(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.CheckConstraint("start_time < end_time", name="working_hours_order"),
        sa.CheckConstraint("weekday BETWEEN 0 AND 6", name="working_hours_weekday_valid"),
        sa.ForeignKeyConstraint(["mechanic_id"], ["mechanics.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "appointments",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("mechanic_id", sa.BigInteger(), nullable=False),
        sa.Column("customer_id", sa.BigInteger(), nullable=False),
        sa.Column("vehicle_id", sa.BigInteger(), nullable=True),
        sa.Column("service_type", sa.Text(), nullable=False),
        sa.Column("period", postgresql.TSTZRANGE(), nullable=False),
        sa.Column("status", sa.Text(), server_default=sa.text("'confirmed'"), nullable=False),
        sa.Column("urgency", sa.Text(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        postgresql.ExcludeConstraint((sa.column("mechanic_id"), "="), (sa.column("period"), "&&"), where=sa.text("status = 'confirmed'"), using="gist", name="appointments_no_overlap"),
        sa.CheckConstraint("status IN ('confirmed', 'cancelled')", name="appointments_status_valid"),
        sa.CheckConstraint("urgency IN ('low', 'medium', 'high', 'critical')", name="appointments_urgency_valid"),
        sa.CheckConstraint("NOT isempty(period) AND NOT lower_inf(period) AND NOT upper_inf(period) AND isfinite(lower(period)) AND isfinite(upper(period)) AND lower_inc(period) AND NOT upper_inc(period)", name="appointments_period_valid"),
        sa.ForeignKeyConstraint(["customer_id"], ["customers.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["mechanic_id"], ["mechanics.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["service_type"], ["service_types.code"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["vehicle_id"], ["vehicles.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key", name="appointments_idempotency_key_key"),
    )


def downgrade() -> None:
    """Drop the tables, dependent ones first. The extension stays: other objects could use it."""
    op.drop_table("appointments")
    op.drop_table("working_hours")
    op.drop_table("vehicles")
    op.drop_table("booking_offers")
    op.drop_table("agenda_blocks")
    op.drop_table("workshop_closures")
    op.drop_table("service_types")
    op.drop_table("messages")
    op.drop_table("mechanics")
    op.drop_table("inbound_events")
    op.drop_table("customers")
