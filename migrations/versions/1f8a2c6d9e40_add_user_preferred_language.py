"""Add user preferred language.

Revision ID: 1f8a2c6d9e40
Revises: c9f4b2a1d6e8
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "1f8a2c6d9e40"
down_revision: Union[str, Sequence[str], None] = "c9f4b2a1d6e8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "preferred_language",
            sa.String(length=2),
            nullable=False,
            server_default="en",
        ),
    )


def downgrade() -> None:
    op.drop_column("users", "preferred_language")
