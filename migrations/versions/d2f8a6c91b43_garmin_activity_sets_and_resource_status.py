"""Add Garmin activity sets and independent resource statuses.

Revision ID: d2f8a6c91b43
Revises: b7d4e91a2c60
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d2f8a6c91b43"
down_revision: Union[str, Sequence[str], None] = "b7d4e91a2c60"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Независимые статусы ресурсов.
    resources = (
        "summary",
        "activity_details",
        "weather",
        "hr_zones",
        "exercise_sets",
    )

    for resource in resources:
        op.add_column(
            "garmin_activity_details",
            sa.Column(
                f"{resource}_status",
                sa.String(length=20),
                nullable=False,
                server_default=sa.text("'pending'"),
            ),
        )
        op.add_column(
            "garmin_activity_details",
            sa.Column(
                f"{resource}_attempted_at",
                sa.DateTime(),
                nullable=True,
            ),
        )
        op.add_column(
            "garmin_activity_details",
            sa.Column(
                f"{resource}_error",
                sa.Text(),
                nullable=True,
            ),
        )

    # Garmin-подходы и периоды отдыха.
    op.create_table(
        "garmin_activity_sets",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workout_id", sa.Integer(), nullable=False),
        sa.Column("message_index", sa.Integer(), nullable=False),

        sa.Column("set_type", sa.String(length=20), nullable=False),
        sa.Column("start_time", sa.DateTime(), nullable=True),
        sa.Column("duration_seconds", sa.Float(), nullable=True),

        sa.Column("repetition_count", sa.Integer(), nullable=True),
        sa.Column("weight", sa.Float(), nullable=True),
        sa.Column("weight_unit", sa.String(length=20), nullable=True),

        sa.Column("exercise_name", sa.String(length=255), nullable=True),
        sa.Column("exercise_category", sa.String(length=100), nullable=True),
        sa.Column("recognition_probability", sa.Float(), nullable=True),

        sa.Column("raw_data", sa.JSON(), nullable=True),

        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),

        sa.ForeignKeyConstraint(
            ["workout_id"],
            ["workouts.id"],
            name="fk_garmin_activity_sets_workout_id_workouts",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "workout_id",
            "message_index",
            name="uq_garmin_activity_sets_workout_message",
        ),
    )

    op.create_index(
        "ix_garmin_activity_sets_id",
        "garmin_activity_sets",
        ["id"],
        unique=False,
    )
    op.create_index(
        "ix_garmin_activity_sets_workout_id",
        "garmin_activity_sets",
        ["workout_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_garmin_activity_sets_workout_id",
        table_name="garmin_activity_sets",
    )
    op.drop_index(
        "ix_garmin_activity_sets_id",
        table_name="garmin_activity_sets",
    )
    op.drop_table("garmin_activity_sets")

    resources = (
        "summary",
        "activity_details",
        "weather",
        "hr_zones",
        "exercise_sets",
    )

    for resource in reversed(resources):
        op.drop_column(
            "garmin_activity_details",
            f"{resource}_error",
        )
        op.drop_column(
            "garmin_activity_details",
            f"{resource}_attempted_at",
        )
        op.drop_column(
            "garmin_activity_details",
            f"{resource}_status",
        )
