"""Add per-user Garmin automatic synchronization settings.

Revision ID: ab41d9e7c205
Revises: d8e6f4a1b2c3
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "ab41d9e7c205"
down_revision: Union[str, Sequence[str], None] = "d8e6f4a1b2c3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "garmin_connections",
        sa.Column(
            "auto_sync_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "garmin_connections",
        sa.Column(
            "auto_sync_time_1",
            sa.String(length=5),
            nullable=False,
            server_default="07:00",
        ),
    )
    op.add_column(
        "garmin_connections",
        sa.Column(
            "auto_sync_time_2",
            sa.String(length=5),
            nullable=False,
            server_default="22:00",
        ),
    )
    op.add_column(
        "garmin_connections",
        sa.Column("last_auto_sync_slot", sa.String(length=16), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("garmin_connections", "last_auto_sync_slot")
    op.drop_column("garmin_connections", "auto_sync_time_2")
    op.drop_column("garmin_connections", "auto_sync_time_1")
    op.drop_column("garmin_connections", "auto_sync_enabled")
