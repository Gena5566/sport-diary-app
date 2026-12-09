from datetime import datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.models.models import (
    User,
    Workout,
    GarminActivityDetails,
    GarminActivitySet,
)
from app.api.garmin import get_latest_garmin_activity


@pytest.fixture
def api_db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)

    Session = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )
    db = Session()

    db.add(User(
        id=1,
        email="api-test@example.com",
        hashed_password="test-password",
        full_name="API Test",
        timezone="Europe/Kyiv",
    ))
    db.commit()

    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_activity_api_returns_garmin_strength_sets_and_summary(api_db):
    workout = Workout(
        owner_id=1,
        external_id="24792670484",
        title="Сил. трен.",
        training_type="strength_training",
        status="completed",
        started_at=datetime(2026, 10, 20, 7, 18, 19),
        duration_seconds=3265,
        calories=471,
    )
    api_db.add(workout)
    api_db.flush()

    details = GarminActivityDetails(
        workout_id=workout.id,
        aerobic_training_effect=3.1,
        anaerobic_training_effect=2.3,
        summary_status="success",
        activity_details_status="success",
        weather_status="success",
        hr_zones_status="success",
        exercise_sets_status="success",
        hr_zones=[
            {
                "zone_number": 1,
                "seconds": 286.83,
                "low_boundary": 100,
                "percentage": 25,
            },
            {
                "zone_number": 2,
                "seconds": 1102.795,
                "low_boundary": 120,
                "percentage": None,
            },
        ],
    )
    api_db.add(details)

    repetitions = [0, 0, 0] + [6] * 30 + [7]

    for index in range(34):
        api_db.add(GarminActivitySet(
            workout_id=workout.id,
            message_index=index * 2,
            set_type="ACTIVE",
            duration_seconds=1315.25 / 34,
            repetition_count=repetitions[index],
            exercise_name=(
                "BENCH_PRESS" if index < 10
                else "SQUAT" if index < 20
                else "PULL_UP"
            ),
            exercise_category="STRENGTH",
        ))

        api_db.add(GarminActivitySet(
            workout_id=workout.id,
            message_index=index * 2 + 1,
            set_type="REST",
            duration_seconds=1950.72 / 34,
        ))

    api_db.commit()

    result = get_latest_garmin_activity(
        workout_id=workout.id,
        current_user=api_db.query(User).filter(User.id == 1).one(),
        db=api_db,
    )

    assert result["status"] == "success"

    activity = result["activity"]
    summary = activity["strength_summary"]

    assert activity["activity_id"] == "24792670484"
    assert len(activity["garmin_sets"]) == 68

    assert summary["source"] == "garmin"
    assert summary["total_exercises"] == 3
    assert summary["total_sets"] == 34
    assert summary["total_rest_periods"] == 34
    assert summary["total_records"] == 68
    assert summary["total_repetitions"] == 187

    assert summary["work_time_seconds"] == pytest.approx(1315.25)
    assert summary["rest_time_seconds"] == pytest.approx(1950.72)
    assert summary["average_set_duration_seconds"] == pytest.approx(
        1315.25 / 34
    )

    assert activity["garmin_details"]["aerobic_training_effect"] == 3.1
    assert activity["garmin_details"]["hr_zones"] == [
        {
            "zone_number": 1,
            "seconds": 286.83,
            "low_boundary": 100,
            "percentage": 25,
        },
        {
            "zone_number": 2,
            "seconds": 1102.795,
            "low_boundary": 120,
            "percentage": None,
        },
    ]
    assert (
        activity["garmin_details"]["resource_status"]["exercise_sets"]["status"]
        == "success"
    )

    active_sets = [
        item for item in activity["garmin_sets"]
        if item["set_type"] == "ACTIVE"
    ]
    assert sum(item["repetition_count"] or 0 for item in active_sets) == 187
    assert sum(
        1 for item in active_sets if item["repetition_count"] == 0
    ) == 3


def test_activity_api_returns_pending_resource_status(api_db):
    workout = Workout(
        owner_id=1,
        external_id="test-pending",
        title="Кардио",
        training_type="indoor_cardio",
        status="completed",
    )
    api_db.add(workout)
    api_db.flush()

    api_db.add(GarminActivityDetails(
        workout_id=workout.id,
        exercise_sets_status="pending",
        weather_status="failed",
        weather_error="Temporary error",
    ))
    api_db.commit()

    result = get_latest_garmin_activity(
        current_user=api_db.query(User).filter(User.id == 1).one(),
        workout_id=workout.id,
        db=api_db,
    )

    statuses = result["activity"]["garmin_details"]["resource_status"]

    assert statuses["exercise_sets"]["status"] == "pending"
    assert statuses["weather"]["status"] == "failed"
    assert statuses["weather"]["error"] == "Temporary error"
    assert result["activity"]["strength_summary"]["source"] == "local"
