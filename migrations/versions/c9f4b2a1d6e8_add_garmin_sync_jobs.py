"""Add persistent Garmin sync jobs.

Revision ID: c9f4b2a1d6e8
Revises: ab41d9e7c205
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c9f4b2a1d6e8"
down_revision: Union[str, Sequence[str], None] = "ab41d9e7c205"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "garmin_connections",
        sa.Column("encrypted_tokens", sa.Text(), nullable=True),
    )
    op.create_table(
        "garmin_sync_jobs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id"),
            nullable=False,
        ),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("stage", sa.String(length=30), nullable=False),
        sa.Column(
            "activity_offset",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "metric_index",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "had_errors",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column("lock_until", sa.DateTime(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
    )
    op.create_index(
        "ix_garmin_sync_jobs_id",
        "garmin_sync_jobs",
        ["id"],
    )
    op.create_index(
        "uq_garmin_sync_jobs_active_user",
        "garmin_sync_jobs",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('queued', 'running')"),
        sqlite_where=sa.text("status IN ('queued', 'running')"),
    )


def downgrade() -> None:
    op.drop_index(
        "uq_garmin_sync_jobs_active_user",
        table_name="garmin_sync_jobs",
    )
    op.drop_index("ix_garmin_sync_jobs_id", table_name="garmin_sync_jobs")
    op.drop_table("garmin_sync_jobs")
    op.drop_column("garmin_connections", "encrypted_tokens")
