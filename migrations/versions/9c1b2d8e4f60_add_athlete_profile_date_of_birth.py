"""Add date of birth to athlete profiles.

Revision ID: 9c1b2d8e4f60
Revises: e7c4b91a6f20
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "9c1b2d8e4f60"
down_revision: Union[str, Sequence[str], None] = "e7c4b91a6f20"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("athlete_profiles") as batch_op:
        batch_op.add_column(
            sa.Column("date_of_birth", sa.Date(), nullable=True)
        )


def downgrade() -> None:
    with op.batch_alter_table("athlete_profiles") as batch_op:
        batch_op.drop_column("date_of_birth")
