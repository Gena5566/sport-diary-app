from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.auth import create_access_token, router as auth_router
from app.api.workouts import router as workouts_router
from app.core.database import Base, get_db
from app.models.models import DataSource, User, Workout


def test_authenticated_user_can_create_list_and_update_owned_workout():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )
    db = session_factory()
    db.add_all([
        User(id=1, email="one@example.com", hashed_password="unused"),
        User(id=2, email="two@example.com", hashed_password="unused"),
    ])
    db.commit()

    app = FastAPI()
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(workouts_router, prefix="/api/v1")

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as client:
            csrf = "workout-create-csrf"
            client.cookies.set("access_token", create_access_token(1))
            client.cookies.set("csrf_token", csrf)
            response = client.post(
                "/api/v1/workouts",
                json={
                    "title": "Вечерний бег",
                    "training_type": "running",
                    "status": "completed",
                    "duration_seconds": 2700,
                    "distance_meters": 7250,
                    "calories": 430,
                    "avg_heart_rate": 142,
                    "max_heart_rate": 174,
                    "perceived_exertion": 6.5,
                    "owner_id": 2,
                },
                headers={"X-CSRF-Token": csrf},
            )

            garmin_source = DataSource(
                code="garmin_connect",
                name="Garmin Connect",
                is_active=True,
            )
            db.add(garmin_source)
            db.flush()
            db.add_all([
                Workout(
                    title="Garmin workout",
                    owner_id=1,
                    source_id=garmin_source.id,
                    external_id="garmin-activity-1",
                    status="completed",
                    started_at=None,
                    duration_seconds=2933.538,
                ),
                Workout(
                    title="Чужая тренировка",
                    owner_id=2,
                    source_id=db.query(DataSource).filter_by(code="manual").one().id,
                    status="completed",
                ),
            ])
            db.commit()
            list_response = client.get("/api/v1/workouts")
            workout_id = response.json()["id"]
            update_response = client.patch(
                f"/api/v1/workouts/{workout_id}",
                json={
                    "title": "Обновлённый бег",
                    "distance_meters": 8000,
                    "notes": "Сохранено из подробностей",
                },
                headers={"X-CSRF-Token": csrf},
            )
            other_workout = db.query(Workout).filter_by(owner_id=2).one()
            foreign_update_response = client.patch(
                f"/api/v1/workouts/{other_workout.id}",
                json={"title": "Чужая тренировка изменена"},
                headers={"X-CSRF-Token": csrf},
            )

        assert response.status_code == 201
        assert response.json()["owner_id"] == 1
        assert response.json()["title"] == "Вечерний бег"
        assert response.json()["distance_meters"] == 7250
        assert list_response.status_code == 200
        listed_workouts = list_response.json()
        assert {item["title"] for item in listed_workouts} == {
            "Вечерний бег",
            "Garmin workout",
        }
        garmin_workout = next(
            item for item in listed_workouts
            if item["title"] == "Garmin workout"
        )
        assert garmin_workout["duration_seconds"] == 2933.538
        assert all(item["owner_id"] == 1 for item in listed_workouts)
        assert update_response.status_code == 200
        assert update_response.json()["title"] == "Обновлённый бег"
        assert update_response.json()["distance_meters"] == 8000
        assert foreign_update_response.status_code == 404
        workout = db.query(Workout).filter_by(
            owner_id=1,
            title="Обновлённый бег",
        ).one()
        assert workout.owner_id == 1
        source = db.query(DataSource).filter_by(code="manual").one()
        assert workout.source_id == source.id
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
