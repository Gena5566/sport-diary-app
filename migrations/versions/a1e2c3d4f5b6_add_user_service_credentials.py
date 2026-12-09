"""Add encrypted per-user service credentials.

Revision ID: a1e2c3d4f5b6
Revises: 9c1b2d8e4f60
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a1e2c3d4f5b6"
down_revision: Union[str, Sequence[str], None] = "9c1b2d8e4f60"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "user_service_credentials",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("provider", sa.String(length=50), nullable=False),
        sa.Column("encrypted_secret", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_user_service_credentials_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "id",
            name=op.f("pk_user_service_credentials"),
        ),
        sa.UniqueConstraint(
            "user_id",
            "provider",
            name="uq_user_service_credentials_user_provider",
        ),
    )
    with op.batch_alter_table("user_service_credentials") as batch_op:
        batch_op.create_index(
            batch_op.f("ix_user_service_credentials_user_id"),
            ["user_id"],
            unique=False,
        )
        batch_op.create_index(
            batch_op.f("ix_user_service_credentials_id"),
            ["id"],
            unique=False,
        )


def downgrade() -> None:
    op.drop_table("user_service_credentials")
