import json
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.models.models import (
    User,
    DataSource,
    Workout,
    WorkoutSegment,
    SegmentType,
    WorkoutExercise,
    ExerciseSet,
    GarminActivityDetails,
    GarminActivitySet,
    SleepSession,
    HealthMeasurement,
    DailyHealthSummary,
)
from app.models.ai_coach import AthleteProfile, AthleteObservation
from app.services.context_assembler import ContextAssembler
from app.utils.athlete import calculate_age


@pytest.fixture
def context_db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=engine)

    TestingSession = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )

    db = TestingSession()

    db.add_all([
        User(
            id=1,
            email="context-user@example.com",
            hashed_password="test-hash",
            full_name="Context User",
            timezone="Europe/Kyiv",
        ),
        User(
            id=2,
            email="other-context-user@example.com",
            hashed_password="test-hash",
            full_name="Other User",
            timezone="Europe/Kyiv",
        ),
    ])

    source = DataSource(
        id=1,
        code="test",
        name="Test source",
    )
    db.add(source)
    db.commit()

    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def seed_context_data(db):
    now = datetime.utcnow()

    profile = AthleteProfile(
        owner_id=1,
        date_of_birth=date(1990, 5, 15),
        age_group="adult",
        sex="male",
        height_cm=178,
        weight_kg=75,
        sports_experience={
            "main_sport": "boxing",
            "level": "intermediate",
        },
        training_goals={
            "primary": "improve endurance",
        },
    )

    other_profile = AthleteProfile(
        owner_id=2,
        age_group="adult",
        sex="female",
        height_cm=165,
        weight_kg=60,
        training_goals={
            "primary": "other user's goal",
        },
    )

    db.add_all([profile, other_profile])

    db.add_all([
        AthleteObservation(
            owner_id=1,
            observation_text="Good recovery after training",
            source_type="manual_note",
            confidence_score=0.95,
        ),
        AthleteObservation(
            owner_id=2,
            observation_text="Private observation of another user",
            source_type="manual_note",
            confidence_score=1.0,
        ),
    ])

    workout = Workout(
        owner_id=1,
        source_id=1,
        title="Strength training",
        training_type="strength",
        external_id="garmin-activity-123",
        started_at=now - timedelta(days=1),
        duration_seconds=3600,
        calories=450,
        avg_heart_rate=130,
        max_heart_rate=165,
        perceived_exertion=7,
        intensity="high",
        notes="Test workout",
    )

    other_workout = Workout(
        owner_id=2,
        source_id=1,
        title="Other user's workout",
        training_type="cardio",
        started_at=now - timedelta(days=1),
        duration_seconds=1800,
    )

    db.add_all([workout, other_workout])
    db.flush()

    segment = WorkoutSegment(
        workout_id=workout.id,
        segment_type=SegmentType.strength,
        name="Main strength block",
        order_index=1,
        duration_seconds=1800,
    )
    db.add(segment)
    db.flush()

    exercise = WorkoutExercise(
        segment_id=segment.id,
        exercise_name="Bench press",
        order_index=1,
        notes="Controlled movement",
    )
    db.add(exercise)
    db.flush()

    exercise_set = ExerciseSet(
        workout_exercise_id=exercise.id,
        set_number=1,
        repetitions=10,
        weight_kg=60,
        duration_seconds=40,
        rest_seconds=90,
        perceived_exertion=7,
    )
    db.add(exercise_set)
    db.add(
        GarminActivityDetails(
            workout_id=workout.id,
            aerobic_training_effect=2.8,
            anaerobic_training_effect=1.4,
            training_benefit="Tempo",
            hr_zone_1_seconds=120,
            hr_zone_2_seconds=300,
            hr_zone_3_seconds=600,
            hr_zone_4_seconds=180,
            hr_zone_5_seconds=20,
            hr_zones=[{"zone": 1, "seconds": 120}],
            summary_status="success",
            activity_details_status="success",
            weather_status="success",
            hr_zones_status="success",
            exercise_sets_status="success",
        )
    )
    db.add_all([
        GarminActivitySet(
            workout_id=workout.id,
            message_index=1,
            set_type="ACTIVE",
            duration_seconds=40,
            repetition_count=10,
            weight=60,
            weight_unit="kg",
            exercise_name="Bench press",
            exercise_category="STRENGTH",
            recognition_probability=0.95,
        ),
        GarminActivitySet(
            workout_id=workout.id,
            message_index=2,
            set_type="REST",
            duration_seconds=90,
        ),
    ])

    db.add_all([
        SleepSession(
            user_id=1,
            source_id=1,
            started_at=now - timedelta(days=1),
            ended_at=now - timedelta(days=1) + timedelta(hours=8),
            duration_seconds=8 * 3600,
            deep_sleep_seconds=90 * 60,
            light_sleep_seconds=4 * 3600,
            rem_sleep_seconds=2 * 3600,
            awake_seconds=30 * 60,
            sleep_score=85,
        ),
        SleepSession(
            user_id=2,
            source_id=1,
            started_at=now - timedelta(days=1),
            ended_at=now - timedelta(days=1) + timedelta(hours=7),
            duration_seconds=7 * 3600,
            sleep_score=50,
        ),
    ])

    db.add_all([
        HealthMeasurement(
            user_id=1,
            source_id=1,
            metric_type="resting_heart_rate",
            value_numeric=52,
            unit="bpm",
            measured_at=now - timedelta(hours=2),
        ),
        HealthMeasurement(
            user_id=2,
            source_id=1,
            metric_type="resting_heart_rate",
            value_numeric=90,
            unit="bpm",
            measured_at=now - timedelta(hours=2),
        ),
        HealthMeasurement(
            user_id=1,
            source_id=1,
            metric_type="wellbeing_readiness",
            value_numeric=8,
            unit="1-10",
            measured_at=now - timedelta(hours=1),
        ),
    ])
    db.add(
        DailyHealthSummary(
            user_id=1,
            source_id=1,
            metric_date=now.date(),
            steps=7500,
            resting_heart_rate=54,
        )
    )

    db.commit()


def test_context_assembler_returns_athlete_profile(context_db):
    seed_context_data(context_db)

    context = ContextAssembler(context_db).assemble_context(1)

    profile = context["athlete_profile"]

    assert profile["age_group"] == "adult"
    assert profile["date_of_birth"] == "1990-05-15"
    assert profile["age"] == calculate_age(date(1990, 5, 15))
    assert profile["sex"] == "male"
    assert profile["height_cm"] == 178
    assert profile["weight_kg"] == 75
    assert profile["sports_experience"]["main_sport"] == "boxing"
    assert profile["training_goals"]["primary"] == "improve endurance"


def test_context_assembler_returns_workouts_and_exercise_sets(context_db):
    seed_context_data(context_db)

    context = ContextAssembler(context_db).assemble_context(1)

    assert len(context["recent_workouts"]) == 1

    workout = context["recent_workouts"][0]

    assert workout["title"] == "Strength training"
    assert workout["duration_minutes"] == 60
    assert workout["calories"] == 450
    assert workout["avg_heart_rate"] == 130
    assert workout["activity_id"] == "garmin-activity-123"
    assert workout["garmin_details"]["aerobic_training_effect"] == 2.8
    assert workout["garmin_details"]["hr_zone_4_seconds"] == 180
    assert workout["garmin_details"]["hr_zones"] == [
        {"zone": 1, "seconds": 120}
    ]
    assert workout["garmin_details"]["resource_status"]["exercise_sets"] == (
        "success"
    )
    assert workout["garmin_strength_summary"] == {
        "active_set_count": 1,
        "total_repetitions": 10,
        "active_time_seconds": 40,
        "rest_period_count": 1,
        "rest_time_seconds": 90,
        "average_active_set_seconds": 40,
    }
    assert [item["set_type"] for item in workout["garmin_sets"]] == [
        "ACTIVE",
        "REST",
    ]

    assert len(workout["segments"]) == 1

    segment = workout["segments"][0]

    assert segment["segment_type"] == "strength"
    assert segment["duration_minutes"] == 30

    assert len(segment["exercises"]) == 1

    exercise = segment["exercises"][0]

    assert exercise["exercise_name"] == "Bench press"
    assert len(exercise["sets"]) == 1

    exercise_set = exercise["sets"][0]

    assert exercise_set["set_number"] == 1
    assert exercise_set["repetitions"] == 10
    assert exercise_set["weight_kg"] == 60.0
    assert exercise_set["rest_seconds"] == 90


def test_context_assembler_returns_observations(context_db):
    seed_context_data(context_db)

    context = ContextAssembler(context_db).assemble_context(1)

    assert len(context["recent_observations"]) == 1

    observation = context["recent_observations"][0]

    assert observation["observation"] == "Good recovery after training"
    assert observation["source_type"] == "manual_note"
    assert observation["confidence_score"] == 0.95


def test_context_assembler_returns_sleep_and_health_metrics(context_db):
    seed_context_data(context_db)

    context = ContextAssembler(context_db).assemble_context(1)

    assert len(context["sleep_history"]) == 1

    sleep = context["sleep_history"][0]

    assert sleep["duration_minutes"] == 480
    assert sleep["deep_sleep_minutes"] == 90
    assert sleep["sleep_score"] == 85
    assert sleep["source"] == "test"
    assert sleep["measured_at"]

    assert len(context["health_metrics"]) == 1

    metric = next(
        item
        for item in context["health_metrics"]
        if item["metric_type"] == "resting_heart_rate"
    )

    assert metric["metric_type"] == "resting_heart_rate"
    assert metric["value"] == 52
    assert metric["unit"] == "bpm"
    assert metric["source"] == "test"

    manual = context["wellbeing_history"][0]["measurements"]["readiness"]
    assert manual["value"] == 8
    assert manual["source"] == "test"
    assert manual["measured_at"]
    assert context["daily_health_history"][0]["measurements"]["steps"] == {
        "value": 7500,
        "unit": "шагов",
        "source": "test",
        "measured_at": context["daily_health_history"][0]["date"],
    }


def test_context_assembler_does_not_return_another_users_data(context_db):
    seed_context_data(context_db)

    context = ContextAssembler(context_db).assemble_context(1)

    serialized_context = str(context)

    assert "Other User" not in serialized_context
    assert "other user's goal" not in serialized_context
    assert "Private observation" not in serialized_context
    assert "Other user's workout" not in serialized_context

    assert "90" not in [
        metric["value"]
        for metric in context["health_metrics"]
    ]


def test_context_assembler_returns_empty_data_for_user_without_profile(context_db):
    context = ContextAssembler(context_db).assemble_context(2)

    assert context["athlete_profile"] == {}
    assert context["recent_observations"] == []
    assert context["recent_workouts"] == []
    assert context["sleep_history"] == []
    assert context["health_metrics"] == []


def test_context_assembler_accepts_profile_with_unfilled_sections(context_db):
    user = User(
        id=3,
        email="partial-context-user@example.com",
        hashed_password="test-hash",
        full_name="Partial Context User",
        timezone="Europe/Kyiv",
    )
    context_db.add(user)
    context_db.add(AthleteProfile(owner_id=3))
    context_db.commit()

    context = ContextAssembler(context_db).assemble_context(3)

    assert context["athlete_profile"]["sports_experience"] is None
    assert context["athlete_profile"]["training_goals"] is None
    assert context["athlete_profile"]["performance_metrics"] is None
    assert context["athlete_profile"]["preferences"] is None
    assert context["athlete_profile"]["schedule_constraints"] is None
    assert context["athlete_profile"]["recovery_profile"] is None
    assert json.loads(json.dumps(context))["athlete_profile"] == context["athlete_profile"]


def test_age_calculation_respects_birthday():
    birth_date = date(2000, 6, 15)

    assert calculate_age(birth_date, today=date(2026, 6, 14)) == 25
    assert calculate_age(birth_date, today=date(2026, 6, 15)) == 26
    assert calculate_age(birth_date, today=date(2026, 6, 16)) == 26


def test_age_calculation_handles_leap_day_birthdays():
    birth_date = date(2000, 2, 29)

    assert calculate_age(birth_date, today=date(2025, 2, 28)) == 24
    assert calculate_age(birth_date, today=date(2025, 3, 1)) == 25
