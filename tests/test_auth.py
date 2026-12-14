from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pwdlib import PasswordHash
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.models.models import (
    DataSource,
    DailyHealthSummary,
    Exercise,
    ExerciseSet,
    GarminActivityDetails,
    GarminActivitySet,
    GarminConnection,
    HealthMeasurement,
    SegmentType,
    SleepSession,
    SourcePayload,
    SyncCursor,
    SyncRun,
    User,
    Workout,
    WorkoutExercise,
    WorkoutMatch,
    WorkoutSegment,
)
from app.api.auth import create_access_token, router as auth_router
from app.models.ai_coach import (
    AthleteObservation,
    AthleteProfile,
    CoachAnalysis,
    CoachRecommendation,
)
from app.models.user_credentials import UserServiceCredential


@pytest.fixture
def auth_client():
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

    hasher = PasswordHash.recommended()
    db.add(
        User(
            id=1,
            email="auth-test@example.com",
            hashed_password=hasher.hash("Correct-Test-Password-123!"),
            full_name="Auth Test",
            timezone="Europe/Kyiv",
        )
    )
    db.commit()

    app = FastAPI()
    app.state.test_db = db
    app.include_router(auth_router, prefix="/api/v1")

    def override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as client:
        yield client

    db.close()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_login_success_sets_auth_and_csrf_cookies(auth_client):
    response = auth_client.post(
        "/api/v1/auth/login",
        json={
            "email": "auth-test@example.com",
            "password": "Correct-Test-Password-123!",
        },
    )

    assert response.status_code == 200
    assert response.json()["id"] == 1
    assert response.json()["email"] == "auth-test@example.com"
    assert response.json()["preferred_language"] == "en"

    assert "access_token" in auth_client.cookies
    assert "csrf_token" in auth_client.cookies

    cookie = response.headers.get("set-cookie", "").lower()
    assert "httponly" in cookie


def test_login_rejects_wrong_password(auth_client):
    response = auth_client.post(
        "/api/v1/auth/login",
        json={
            "email": "auth-test@example.com",
            "password": "Wrong-Password-123!",
        },
    )

    assert response.status_code == 401
    assert "access_token" not in auth_client.cookies


def test_me_rejects_unauthenticated_request(auth_client):
    response = auth_client.get("/api/v1/auth/me")

    assert response.status_code == 401


def test_me_returns_current_user_after_login(auth_client):
    login_response = auth_client.post(
        "/api/v1/auth/login",
        json={
            "email": "auth-test@example.com",
            "password": "Correct-Test-Password-123!",
        },
    )
    assert login_response.status_code == 200

    response = auth_client.get("/api/v1/auth/me")

    assert response.status_code == 200
    assert response.json() == {
        "id": 1,
        "email": "auth-test@example.com",
        "full_name": "Auth Test",
        "timezone": "Europe/Kyiv",
        "preferred_language": "en",
        "streak_days": 0,
    }


def test_registration_persists_selected_language(auth_client):
    response = auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": "ukrainian-test@example.com",
            "password": "Correct-Test-Password-123!",
            "full_name": "Test Athlete",
            "preferred_language": "uk",
        },
    )

    assert response.status_code == 201
    assert response.json()["preferred_language"] == "uk"
    assert auth_client.get("/api/v1/auth/me").json()["preferred_language"] == "uk"


def test_registration_rejects_unsupported_language(auth_client):
    response = auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": "unsupported-language@example.com",
            "password": "Correct-Test-Password-123!",
            "preferred_language": "fr",
        },
    )

    assert response.status_code == 422


def test_user_can_update_language_with_csrf(auth_client):
    login_response = auth_client.post(
        "/api/v1/auth/login",
        json={
            "email": "auth-test@example.com",
            "password": "Correct-Test-Password-123!",
        },
    )
    assert login_response.status_code == 200
    csrf_token = auth_client.cookies.get("csrf_token")

    response = auth_client.put(
        "/api/v1/auth/language",
        json={"preferred_language": "ru"},
        headers={"X-CSRF-Token": csrf_token},
    )

    assert response.status_code == 200
    assert response.json()["preferred_language"] == "ru"
    assert auth_client.get("/api/v1/auth/me").json()["preferred_language"] == "ru"

    rejected = auth_client.put(
        "/api/v1/auth/language",
        json={"preferred_language": "fr"},
        headers={"X-CSRF-Token": csrf_token},
    )
    assert rejected.status_code == 422


def test_user_can_update_timezone_with_csrf(auth_client):
    login_response = auth_client.post(
        "/api/v1/auth/login",
        json={
            "email": "auth-test@example.com",
            "password": "Correct-Test-Password-123!",
        },
    )
    assert login_response.status_code == 200
    csrf_token = auth_client.cookies.get("csrf_token")

    response = auth_client.put(
        "/api/v1/auth/timezone",
        json={"timezone": "America/Los_Angeles"},
        headers={"X-CSRF-Token": csrf_token},
    )

    assert response.status_code == 200
    assert response.json()["timezone"] == "America/Los_Angeles"
    assert auth_client.get("/api/v1/auth/me").json()["timezone"] == "America/Los_Angeles"

    rejected = auth_client.put(
        "/api/v1/auth/timezone",
        json={"timezone": "Not/A-Timezone"},
        headers={"X-CSRF-Token": csrf_token},
    )
    assert rejected.status_code == 422


def test_me_reports_consecutive_completed_training_days(auth_client):
    db = auth_client.app.state.test_db
    user_timezone = ZoneInfo("Europe/Kyiv")
    today = datetime.now(user_timezone).date()

    def workout_time(days_ago):
        local_time = datetime.combine(
            today - timedelta(days=days_ago),
            datetime.min.time(),
            tzinfo=user_timezone,
        ) + timedelta(hours=12)
        return local_time.astimezone(timezone.utc).replace(tzinfo=None)

    db.add_all(
        [
            Workout(
                owner_id=1,
                title="Today's training",
                status="completed",
                started_at=workout_time(0),
            ),
            Workout(
                owner_id=1,
                title="Duplicate same-day training",
                status="completed",
                started_at=workout_time(0) + timedelta(hours=1),
            ),
            Workout(
                owner_id=1,
                title="Yesterday's training",
                status="completed",
                started_at=workout_time(1),
            ),
            Workout(
                owner_id=1,
                title="Older gap",
                status="completed",
                started_at=workout_time(3),
            ),
            Workout(
                owner_id=1,
                title="Planned workout",
                status="planned",
                started_at=workout_time(0),
            ),
            Workout(
                owner_id=2,
                title="Another athlete's workout",
                status="completed",
                started_at=workout_time(0),
            ),
        ]
    )
    db.commit()
    auth_client.cookies.set("access_token", create_access_token(1))

    response = auth_client.get("/api/v1/auth/me")

    assert response.status_code == 200
    assert response.json()["streak_days"] == 2


def test_me_streak_can_continue_from_yesterday_but_expires_after_a_missed_day(
    auth_client,
):
    db = auth_client.app.state.test_db
    user_timezone = ZoneInfo("Europe/Kyiv")
    today = datetime.now(user_timezone).date()
    yesterday_at_noon = datetime.combine(
        today - timedelta(days=1),
        datetime.min.time(),
        tzinfo=user_timezone,
    ) + timedelta(hours=12)
    db.add(
        Workout(
            owner_id=1,
            title="Yesterday",
            status="completed",
            started_at=yesterday_at_noon.astimezone(timezone.utc).replace(
                tzinfo=None
            ),
        )
    )
    db.commit()
    auth_client.cookies.set("access_token", create_access_token(1))

    assert auth_client.get("/api/v1/auth/me").json()["streak_days"] == 1

    workout = db.query(Workout).filter_by(owner_id=1).one()
    workout.started_at -= timedelta(days=1)
    db.commit()

    assert auth_client.get("/api/v1/auth/me").json()["streak_days"] == 0


def test_logout_requires_valid_csrf_token(auth_client):
    login_response = auth_client.post(
        "/api/v1/auth/login",
        json={
            "email": "auth-test@example.com",
            "password": "Correct-Test-Password-123!",
        },
    )
    assert login_response.status_code == 200

    csrf_token = auth_client.cookies.get("csrf_token")
    assert csrf_token

    rejected = auth_client.post(
        "/api/v1/auth/logout",
        headers={"X-CSRF-Token": "incorrect-token"},
    )
    assert rejected.status_code == 403

    accepted = auth_client.post(
        "/api/v1/auth/logout",
        headers={"X-CSRF-Token": csrf_token},
    )
    assert accepted.status_code == 200

    me_response = auth_client.get("/api/v1/auth/me")
    assert me_response.status_code == 401


def test_password_change_requires_csrf_and_current_password(auth_client):
    login_response = auth_client.post(
        "/api/v1/auth/login",
        json={
            "email": "auth-test@example.com",
            "password": "Correct-Test-Password-123!",
        },
    )
    assert login_response.status_code == 200
    csrf_token = auth_client.cookies.get("csrf_token")

    rejected = auth_client.post(
        "/api/v1/auth/password",
        json={
            "current_password": "wrong-current-password",
            "new_password": "New-Correct-Password-123!",
        },
        headers={"X-CSRF-Token": csrf_token},
    )
    assert rejected.status_code == 400

    missing_csrf = auth_client.post(
        "/api/v1/auth/password",
        json={
            "current_password": "Correct-Test-Password-123!",
            "new_password": "New-Correct-Password-123!",
        },
    )
    assert missing_csrf.status_code == 403

    changed = auth_client.post(
        "/api/v1/auth/password",
        json={
            "current_password": "Correct-Test-Password-123!",
            "new_password": "New-Correct-Password-123!",
        },
        headers={"X-CSRF-Token": csrf_token},
    )
    assert changed.status_code == 200
    assert changed.json() == {"status": "updated"}
    assert auth_client.get("/api/v1/auth/me").status_code == 200

    user = auth_client.app.state.test_db.query(User).filter_by(id=1).one()
    assert PasswordHash.recommended().verify(
        "New-Correct-Password-123!",
        user.hashed_password,
    )


def test_account_deletion_removes_owned_data_and_keeps_other_users(
    auth_client,
    monkeypatch,
):
    from app.api import auth as auth_api

    db = auth_client.app.state.test_db
    hasher = PasswordHash.recommended()
    other_user = User(
        id=2,
        email="other-auth-test@example.com",
        hashed_password=hasher.hash("Other-Correct-Password-123!"),
        full_name="Other user",
        timezone="Europe/Kyiv",
    )
    source = DataSource(id=1, code="account-delete-test", name="Test source")
    db.add_all([other_user, source])
    db.flush()

    db.add_all([
        AthleteProfile(owner_id=1, sports_experience={"main_sport": "running"}),
        AthleteObservation(owner_id=1, observation_text="Private note"),
        CoachAnalysis(owner_id=1, ai_conclusions="Private analysis"),
        UserServiceCredential(
            user_id=1,
            provider="gemini",
            encrypted_secret="encrypted-test-secret",
        ),
        GarminConnection(
            id=1,
            user_id=1,
            encrypted_credentials="encrypted-garmin-secret",
        ),
        DailyHealthSummary(
            user_id=1,
            source_id=source.id,
            metric_date=date.today(),
        ),
        HealthMeasurement(
            user_id=1,
            source_id=source.id,
            metric_type="resting_heart_rate",
            value_numeric=55,
        ),
        SleepSession(
            user_id=1,
            source_id=source.id,
            started_at=datetime.utcnow() - timedelta(hours=8),
            ended_at=datetime.utcnow(),
        ),
        SourcePayload(
            user_id=1,
            source_id=source.id,
            payload_type="test",
            payload={"private": True},
        ),
        Exercise(owner_id=1, name="Personal exercise"),
    ])
    db.flush()

    own_workout = Workout(
        id=1,
        owner_id=1,
        source_id=source.id,
        title="Private workout",
    )
    other_workout = Workout(
        id=2,
        owner_id=2,
        source_id=source.id,
        title="Other workout",
    )
    db.add_all([own_workout, other_workout])
    db.flush()

    segment = WorkoutSegment(
        id=1,
        workout_id=own_workout.id,
        segment_type=SegmentType.strength,
        name="Strength",
    )
    db.add(segment)
    db.flush()
    workout_exercise = WorkoutExercise(
        id=1,
        segment_id=segment.id,
        exercise_id=db.query(Exercise.id).filter_by(owner_id=1).scalar(),
        exercise_name="Personal exercise",
    )
    db.add(workout_exercise)
    db.flush()
    db.add_all([
        ExerciseSet(workout_exercise_id=workout_exercise.id, repetitions=10),
        GarminActivityDetails(workout_id=own_workout.id),
        GarminActivitySet(
            workout_id=own_workout.id,
            message_index=0,
            set_type="active",
        ),
        WorkoutMatch(
            manual_workout_id=own_workout.id,
            source_workout_id=other_workout.id,
        ),
        SyncCursor(connection_id=1, data_type="activities"),
        SyncRun(connection_id=1, source_id=source.id),
        CoachRecommendation(
            owner_id=1,
            analysis_id=1,
            change_type="rest",
            rationale="Private recommendation",
        ),
    ])
    db.commit()
    monkeypatch.setattr(auth_api, "delete_user_garmin_tokens", lambda user_id: None)

    login_response = auth_client.post(
        "/api/v1/auth/login",
        json={
            "email": "auth-test@example.com",
            "password": "Correct-Test-Password-123!",
        },
    )
    assert login_response.status_code == 200
    csrf_token = auth_client.cookies.get("csrf_token")

    wrong_password = auth_client.post(
        "/api/v1/auth/account/delete",
        json={"current_password": "wrong-current-password"},
        headers={"X-CSRF-Token": csrf_token},
    )
    assert wrong_password.status_code == 400
    assert db.query(User).filter_by(id=1).one_or_none() is not None

    response = auth_client.post(
        "/api/v1/auth/account/delete",
        json={"current_password": "Correct-Test-Password-123!"},
        headers={"X-CSRF-Token": csrf_token},
    )

    assert response.status_code == 200
    assert response.json() == {"status": "deleted"}
    assert auth_client.get("/api/v1/auth/me").status_code == 401

    assert db.query(User).filter_by(id=1).one_or_none() is None
    assert db.query(User).filter_by(id=2).one_or_none() is not None
    assert db.query(AthleteProfile).filter_by(owner_id=1).count() == 0
    assert db.query(AthleteObservation).filter_by(owner_id=1).count() == 0
    assert db.query(CoachAnalysis).filter_by(owner_id=1).count() == 0
    assert db.query(CoachRecommendation).filter_by(owner_id=1).count() == 0
    assert db.query(UserServiceCredential).filter_by(user_id=1).count() == 0
    assert db.query(GarminConnection).filter_by(user_id=1).count() == 0
    assert db.query(SyncCursor).filter_by(connection_id=1).count() == 0
    assert db.query(SyncRun).filter_by(connection_id=1).count() == 0
    assert db.query(Workout).filter_by(owner_id=1).count() == 0
    assert db.query(Workout).filter_by(owner_id=2).count() == 1
    assert db.query(WorkoutMatch).count() == 0
    assert db.query(Exercise).filter_by(owner_id=1).count() == 0
    assert db.query(WorkoutSegment).filter_by(workout_id=1).count() == 0
    assert db.query(WorkoutExercise).filter_by(segment_id=1).count() == 0
    assert db.query(ExerciseSet).filter_by(workout_exercise_id=1).count() == 0
    assert db.query(GarminActivityDetails).filter_by(workout_id=1).count() == 0
    assert db.query(GarminActivitySet).filter_by(workout_id=1).count() == 0
    assert db.query(DailyHealthSummary).filter_by(user_id=1).count() == 0
    assert db.query(HealthMeasurement).filter_by(user_id=1).count() == 0
    assert db.query(SleepSession).filter_by(user_id=1).count() == 0
    assert db.query(SourcePayload).filter_by(user_id=1).count() == 0


def test_register_success_and_auto_login(auth_client):
    response = auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": "  NEW-USER@EXAMPLE.COM  ",
            "password": "New-Strong-Password-123!",
            "full_name": "New User",
            "id": 1,
            "owner_id": 1,
        },
    )

    assert response.status_code == 201
    data = response.json()

    assert data["id"] == 2
    assert data["email"] == "new-user@example.com"
    assert data["full_name"] == "New User"
    assert data["timezone"] == "Europe/Kyiv"
    assert data["preferred_language"] == "en"

    assert "access_token" in auth_client.cookies
    assert "csrf_token" in auth_client.cookies

    me = auth_client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["id"] == 2
    assert me.json()["preferred_language"] == "en"

    user = (
        auth_client.app.state.test_db.query(User)
        .filter(User.id == 2)
        .one()
    )

    assert user.hashed_password != "New-Strong-Password-123!"
    assert PasswordHash.recommended().verify(
        "New-Strong-Password-123!",
        user.hashed_password,
    )


def test_register_rejects_existing_email(auth_client):
    response = auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": "AUTH-TEST@example.com",
            "password": "Another-Strong-Password-123!",
        },
    )

    assert response.status_code == 409


def test_register_rejects_short_password(auth_client):
    response = auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": "short-password@example.com",
            "password": "short",
        },
    )

    assert response.status_code == 422


def test_register_does_not_allow_client_to_choose_user_id(auth_client):
    response = auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": "spoof@example.com",
            "password": "Strong-Password-12345!",
            "id": 1,
            "owner_id": 1,
        },
    )

    assert response.status_code == 201
    assert response.json()["id"] == 2

    me = auth_client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["id"] == 2
