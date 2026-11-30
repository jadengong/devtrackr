"""Enforce one active timer per owner."""

import sqlalchemy as sa
from alembic import op

revision = "one_active_timer_per_owner"
down_revision = "add_activity_logs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Block timer writes between duplicate cleanup and index creation.
    op.execute("LOCK TABLE time_entries IN SHARE ROW EXCLUSIVE MODE")
    # Keep the earliest timer active and retain the remaining entries as paused.
    op.execute(
        """
        WITH ranked AS (
            SELECT id, row_number() OVER (
                PARTITION BY owner_id ORDER BY start_time, id
            ) AS position
            FROM time_entries
            WHERE status = 'active'
        )
        UPDATE time_entries
        SET status = 'paused', updated_at = now()
        FROM ranked
        WHERE time_entries.id = ranked.id AND ranked.position > 1
        """
    )
    op.create_index(
        "uq_time_entries_active_owner",
        "time_entries",
        ["owner_id"],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
    )


def downgrade() -> None:
    op.drop_index("uq_time_entries_active_owner", table_name="time_entries")
