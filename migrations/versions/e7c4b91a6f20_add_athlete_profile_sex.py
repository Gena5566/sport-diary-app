"""Add sex to athlete profiles.

Revision ID: e7c4b91a6f20
Revises: d2f8a6c91b43
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e7c4b91a6f20"
down_revision: Union[str, Sequence[str], None] = "d2f8a6c91b43"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "athlete_profiles",
        sa.Column("sex", sa.String(length=10), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("athlete_profiles", "sex")
