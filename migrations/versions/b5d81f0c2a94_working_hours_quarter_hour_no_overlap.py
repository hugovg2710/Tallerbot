"""working hours on quarter hours and without overlaps

Revision ID: b5d81f0c2a94
Revises: 3e273b52b09f
Create Date: 2026-12-07 10:00:00.000000

The expressions are literal on purpose, as in sql/schema_draft.sql: a migration
is a snapshot and must not change when the models do.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "b5d81f0c2a94"
down_revision: str | Sequence[str] | None = "3e273b52b09f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the quarter-hour check and the overlap exclusion to working_hours.

    It fails if a stored window already breaks them: fix the data before migrating.
    """
    op.create_check_constraint(
        "working_hours_quarter_hour",
        "working_hours",
        "EXTRACT(epoch FROM start_time) % 900 = 0 AND EXTRACT(epoch FROM end_time) % 900 = 0",
    )
    # Raw SQL: op.create_exclude_constraint only accepts columns, not the tsrange(...) expression.
    op.execute("ALTER TABLE working_hours ADD CONSTRAINT working_hours_no_overlap EXCLUDE USING gist (mechanic_id WITH =, weekday WITH =, tsrange(DATE '2000-01-03' + start_time, DATE '2000-01-03' + end_time, '[)') WITH &&)")


def downgrade() -> None:
    """Drop both constraints; the data is not touched."""
    op.drop_constraint("working_hours_no_overlap", "working_hours")
    op.drop_constraint("working_hours_quarter_hour", "working_hours")
