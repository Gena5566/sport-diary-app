"""Require an owner for every workout.

Revision ID: e3a8b1c6d920
Revises: c4e7a9d2f610
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e3a8b1c6d920"
down_revision: Union[str, Sequence[str], None] = "c4e7a9d2f610"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    connection = op.get_bind()
    unowned_count = connection.execute(
        sa.text("SELECT COUNT(*) FROM workouts WHERE owner_id IS NULL")
    ).scalar_one()
    if unowned_count:
        raise RuntimeError(
            "Cannot require workout owners while unowned workouts exist."
        )

    with op.batch_alter_table("workouts") as batch_op:
        batch_op.alter_column(
            "owner_id",
            existing_type=sa.Integer(),
            nullable=False,
        )


def downgrade() -> None:
    with op.batch_alter_table("workouts") as batch_op:
        batch_op.alter_column(
            "owner_id",
            existing_type=sa.Integer(),
            nullable=True,
        )
