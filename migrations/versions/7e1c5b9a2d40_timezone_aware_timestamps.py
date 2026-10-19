"""Store timestamps with a timezone and record the timezone of saved days.

Existing timestamps were written as UTC, so they are converted with
AT TIME ZONE 'UTC' to keep the same instant.

Revision ID: 7e1c5b9a2d40
Revises: 7c1e2b9d4a10
Create Date: 2026-10-19 17:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = "7e1c5b9a2d40"
down_revision = "7c1e2b9d4a10"
branch_labels = None
depends_on = None


# (table, column, nullable)
TIMESTAMP_COLUMNS = (
    ("food_logs", "logged_at", False),
    ("activity_logs", "logged_at", False),
    ("saved_eating_days", "saved_at", False),
    ("user_activity_baselines", "changed_at", False),
    ("api_tokens", "created_at", False),
    ("api_tokens", "last_used_at", True),
)


def upgrade():
    for table, column, nullable in TIMESTAMP_COLUMNS:
        op.alter_column(
            table, column,
            type_=sa.DateTime(timezone=True),
            existing_type=sa.DateTime(),
            existing_nullable=nullable,
            postgresql_using=f"{column} AT TIME ZONE 'UTC'",
        )
    op.add_column(
        "saved_eating_days",
        sa.Column("timezone", sa.String(length=64), nullable=False, server_default="UTC"),
    )


def downgrade():
    op.drop_column("saved_eating_days", "timezone")
    for table, column, nullable in TIMESTAMP_COLUMNS:
        op.alter_column(
            table, column,
            type_=sa.DateTime(),
            existing_type=sa.DateTime(timezone=True),
            existing_nullable=nullable,
            postgresql_using=f"{column} AT TIME ZONE 'UTC'",
        )
