"""Add detailed Garmin activity metrics.

Revision ID: b7d4e91a2c60
Revises: caf26c62701d
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b7d4e91a2c60"
down_revision: Union[str, Sequence[str], None] = "caf26c62701d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "garmin_activity_details",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("workout_id", sa.Integer(), nullable=False),

        sa.Column("aerobic_training_effect", sa.Float(), nullable=True),
        sa.Column("anaerobic_training_effect", sa.Float(), nullable=True),
        sa.Column("training_benefit", sa.String(length=255), nullable=True),

        sa.Column("min_elevation_meters", sa.Float(), nullable=True),
        sa.Column("max_elevation_meters", sa.Float(), nullable=True),
        sa.Column("avg_elevation_meters", sa.Float(), nullable=True),

        sa.Column("min_temperature_celsius", sa.Float(), nullable=True),
        sa.Column("max_temperature_celsius", sa.Float(), nullable=True),
        sa.Column("avg_temperature_celsius", sa.Float(), nullable=True),

        sa.Column("hr_zone_1_seconds", sa.Integer(), nullable=True),
        sa.Column("hr_zone_2_seconds", sa.Integer(), nullable=True),
        sa.Column("hr_zone_3_seconds", sa.Integer(), nullable=True),
        sa.Column("hr_zone_4_seconds", sa.Integer(), nullable=True),
        sa.Column("hr_zone_5_seconds", sa.Integer(), nullable=True),

        sa.Column("hr_zones", sa.JSON(), nullable=True),

        sa.Column("raw_activity_details", sa.JSON(), nullable=True),
        sa.Column("raw_weather", sa.JSON(), nullable=True),
        sa.Column("raw_hr_zones", sa.JSON(), nullable=True),

        sa.Column("fetched_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),

        sa.ForeignKeyConstraint(
            ["workout_id"],
            ["workouts.id"],
            name=op.f("fk_garmin_activity_details_workout_id_workouts"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "id",
            name=op.f("pk_garmin_activity_details"),
        ),
        sa.UniqueConstraint(
            "workout_id",
            name=op.f("uq_garmin_activity_details_workout_id"),
        ),
    )

    with op.batch_alter_table(
        "garmin_activity_details",
        schema=None,
    ) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_garmin_activity_details_id"),
            ["id"],
            unique=False,
        )


def downgrade() -> None:
    with op.batch_alter_table(
        "garmin_activity_details",
        schema=None,
    ) as batch_op:
        batch_op.drop_index(
            batch_op.f("ix_garmin_activity_details_id")
        )

    op.drop_table("garmin_activity_details")
