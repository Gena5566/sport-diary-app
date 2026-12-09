"""Scope workout external-ID uniqueness to its owner.

Revision ID: c4e7a9d2f610
Revises: a1e2c3d4f5b6
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c4e7a9d2f610"
down_revision: Union[str, Sequence[str], None] = "a1e2c3d4f5b6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_index(
        "uq_workout_source_external_id",
        table_name="workouts",
    )
    op.create_index(
        "uq_workout_owner_source_external_id",
        "workouts",
        ["owner_id", "source_id", "external_id"],
        unique=True,
    )


def downgrade() -> None:
    connection = op.get_bind()
    duplicate_count = connection.execute(
        sa.text(
            """
            SELECT COUNT(*)
            FROM (
                SELECT source_id, external_id
                FROM workouts
                WHERE source_id IS NOT NULL
                  AND external_id IS NOT NULL
                GROUP BY source_id, external_id
                HAVING COUNT(*) > 1
            )
            """
        )
    ).scalar_one()
    if duplicate_count:
        raise RuntimeError(
            "Cannot restore global workout external-ID uniqueness while "
            "different owners have matching source/external IDs."
        )

    op.drop_index(
        "uq_workout_owner_source_external_id",
        table_name="workouts",
    )
    op.create_index(
        "uq_workout_source_external_id",
        "workouts",
        ["source_id", "external_id"],
        unique=True,
    )
