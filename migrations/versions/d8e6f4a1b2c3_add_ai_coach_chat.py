"""Add persistent AI coach conversations and messages.

Revision ID: d8e6f4a1b2c3
Revises: f6a2d9c31480
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d8e6f4a1b2c3"
down_revision: Union[str, Sequence[str], None] = "f6a2d9c31480"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "coach_conversations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("owner_id", sa.Integer(), nullable=False),
        sa.Column(
            "title",
            sa.String(length=120),
            nullable=False,
            server_default="Новый диалог",
        ),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column(
            "summary_through_message_id",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["owner_id"],
            ["users.id"],
            name="fk_coach_conversations_owner_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_coach_conversations"),
    )
    op.create_index(
        "ix_coach_conversations_id",
        "coach_conversations",
        ["id"],
    )
    op.create_index(
        "ix_coach_conversations_owner_id",
        "coach_conversations",
        ["owner_id"],
    )
    op.create_index(
        "ix_coach_conversations_owner_updated",
        "coach_conversations",
        ["owner_id", "updated_at"],
    )

    op.create_table(
        "coach_chat_messages",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("conversation_id", sa.Integer(), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["conversation_id"],
            ["coach_conversations.id"],
            name="fk_coach_chat_messages_conversation_id_coach_conversations",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_coach_chat_messages"),
    )
    op.create_index(
        "ix_coach_chat_messages_id",
        "coach_chat_messages",
        ["id"],
    )
    op.create_index(
        "ix_coach_chat_messages_conversation_id",
        "coach_chat_messages",
        ["conversation_id"],
    )
    op.create_index(
        "ix_coach_chat_messages_conversation_id_id",
        "coach_chat_messages",
        ["conversation_id", "id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_coach_chat_messages_conversation_id_id",
        table_name="coach_chat_messages",
    )
    op.drop_index(
        "ix_coach_chat_messages_conversation_id",
        table_name="coach_chat_messages",
    )
    op.drop_index("ix_coach_chat_messages_id", table_name="coach_chat_messages")
    op.drop_table("coach_chat_messages")
    op.drop_index(
        "ix_coach_conversations_owner_updated",
        table_name="coach_conversations",
    )
    op.drop_index(
        "ix_coach_conversations_owner_id",
        table_name="coach_conversations",
    )
    op.drop_index("ix_coach_conversations_id", table_name="coach_conversations")
    op.drop_table("coach_conversations")
