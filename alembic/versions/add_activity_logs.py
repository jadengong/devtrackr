"""Create the activity log table.

Revision ID: add_activity_logs
Revises: add_fulltext_search_index
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "add_activity_logs"
down_revision = "add_fulltext_search_index"
branch_labels = None
depends_on = None

activity_type = postgresql.ENUM(
    "TASK_CREATED",
    "TASK_UPDATED",
    "TASK_DELETED",
    "TASK_ARCHIVED",
    "TASK_UNARCHIVED",
    "TIMER_STARTED",
    "TIMER_STOPPED",
    name="activitytype",
    create_type=False,
)


def upgrade() -> None:
    activity_type.create(op.get_bind())
    op.create_table(
        "activity_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("activity_type", activity_type, nullable=False),
        sa.Column("entity_type", sa.String(50), nullable=False),
        sa.Column("entity_id", sa.Integer()),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("activity_metadata", sa.JSON()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    for column in ("id", "user_id", "activity_type", "created_at"):
        op.create_index(f"ix_activity_logs_{column}", "activity_logs", [column])
    op.create_index(
        "ix_activity_logs_user_created", "activity_logs", ["user_id", "created_at"]
    )
    op.create_index(
        "ix_activity_logs_type_created",
        "activity_logs",
        ["activity_type", "created_at"],
    )


def downgrade() -> None:
    op.drop_table("activity_logs")
    activity_type.drop(op.get_bind())
