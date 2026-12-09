"""Enforce one sleep session per user, source, and sleep date.

Revision ID: f6a2d9c31480
Revises: e3a8b1c6d920
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f6a2d9c31480"
down_revision: Union[str, Sequence[str], None] = "e3a8b1c6d920"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    connection = op.get_bind()
    duplicate_count = connection.execute(
        sa.text(
            """
            SELECT COUNT(*)
            FROM (
                SELECT user_id, source_id, sleep_date
                FROM sleep_sessions
                WHERE sleep_date IS NOT NULL
                GROUP BY user_id, source_id, sleep_date
                HAVING COUNT(*) > 1
            )
            """
        )
    ).scalar_one()
    if duplicate_count:
        raise RuntimeError(
            "Cannot enforce daily sleep uniqueness while duplicate sessions exist."
        )

    with op.batch_alter_table("sleep_sessions") as batch_op:
        batch_op.create_unique_constraint(
            "uq_sleep_sessions_user_source_sleep_date",
            ["user_id", "source_id", "sleep_date"],
        )


def downgrade() -> None:
    with op.batch_alter_table("sleep_sessions") as batch_op:
        batch_op.drop_constraint(
            "uq_sleep_sessions_user_source_sleep_date",
            type_="unique",
        )
