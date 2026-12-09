import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pwdlib import PasswordHash
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.models.models import (
    User,
    Exercise,
    ExerciseCategory,
)
from app.api.auth import router as auth_router
from app.api.exercises import router as exercises_router
from app.schemas.schemas import ExerciseCreate


PASSWORD = "Correct-Test-Password-123!"


@pytest.fixture
def exercise_client():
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

    db.add_all([
        User(
            id=1,
            email="exercise-user@example.com",
            hashed_password=hasher.hash(PASSWORD),
            full_name="Exercise User",
            timezone="Europe/Kyiv",
        ),
        User(
            id=2,
            email="other-user@example.com",
            hashed_password=hasher.hash(PASSWORD),
            full_name="Other User",
            timezone="Europe/Kyiv",
        ),
    ])
    db.flush()

    category = ExerciseCategory(
        id=1,
        name="Strength",
        description="Strength exercises",
    )
    db.add(category)
    db.flush()

    db.add_all([
        Exercise(
            id=1,
            category_id=category.id,
            owner_id=None,
            name="Shared active exercise",
            is_active=True,
        ),
        Exercise(
            id=2,
            category_id=category.id,
            owner_id=None,
            name="Shared inactive exercise",
            is_active=False,
        ),
        Exercise(
            id=3,
            category_id=category.id,
            owner_id=2,
            name="Private exercise",
            is_active=True,
        ),
    ])
    db.commit()

    app = FastAPI()
    app.state.test_db = db

    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(exercises_router, prefix="/api/v1")

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as client:
        yield client

    db.close()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def login(client):
    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "exercise-user@example.com",
            "password": PASSWORD,
        },
    )
    assert response.status_code == 200
    return client.cookies.get("csrf_token")


def test_exercise_categories_require_authentication(exercise_client):
    response = exercise_client.get("/api/v1/exercise-categories")

    assert response.status_code == 401


def test_exercises_require_authentication(exercise_client):
    response = exercise_client.get("/api/v1/exercises")

    assert response.status_code == 401


def test_authenticated_user_can_read_shared_categories(exercise_client):
    login(exercise_client)

    response = exercise_client.get("/api/v1/exercise-categories")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["name"] == "Strength"


def test_user_sees_only_active_shared_exercises(exercise_client):
    login(exercise_client)

    response = exercise_client.get("/api/v1/exercises")

    assert response.status_code == 200

    exercises = response.json()

    assert len(exercises) == 1
    assert exercises[0]["id"] == 1
    assert exercises[0]["name"] == "Shared active exercise"
    assert exercises[0]["owner_id"] is None


def test_user_cannot_get_private_exercise_by_id(exercise_client):
    login(exercise_client)

    response = exercise_client.get("/api/v1/exercises/3")

    assert response.status_code == 404


def test_user_cannot_get_inactive_shared_exercise_by_id(exercise_client):
    login(exercise_client)

    response = exercise_client.get("/api/v1/exercises/2")

    assert response.status_code == 404


def test_exercise_list_does_not_accept_owner_id_as_filter(exercise_client):
    login(exercise_client)

    response = exercise_client.get(
        "/api/v1/exercises",
        params={"owner_id": 2},
    )

    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [1]


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "/api/v1/exercise-categories"),
        ("PATCH", "/api/v1/exercise-categories/1"),
        ("DELETE", "/api/v1/exercise-categories/1"),
        ("POST", "/api/v1/exercises"),
        ("PATCH", "/api/v1/exercises/1"),
        ("DELETE", "/api/v1/exercises/1"),
    ],
)
def test_catalog_modification_is_forbidden(
    exercise_client,
    method,
    path,
):
    csrf_token = login(exercise_client)

    response = exercise_client.request(
        method,
        path,
        headers={"X-CSRF-Token": csrf_token},
    )

    assert response.status_code == 403
    assert "read-only" in response.json()["detail"]


def test_catalog_modification_requires_csrf(exercise_client):
    login(exercise_client)

    response = exercise_client.patch(
        "/api/v1/exercises/1",
        headers={"X-CSRF-Token": "invalid-token"},
    )

    assert response.status_code == 403


def test_exercise_create_schema_does_not_expose_owner_id():
    assert "owner_id" not in ExerciseCreate.model_fields

    payload = ExerciseCreate.model_validate({
        "name": "New exercise",
        "owner_id": 2,
    })

    assert not hasattr(payload, "owner_id")
