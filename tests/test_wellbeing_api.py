from datetime import date

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.auth import create_access_token, router as auth_router
from app.api.wellbeing import router as wellbeing_router
from app.core.database import Base, get_db
from app.models.models import DataSource, HealthMeasurement, User


def create_wellbeing_client():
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
        User(id=1, email="wellbeing@example.com", hashed_password="unused"),
        User(id=2, email="other@example.com", hashed_password="unused"),
    ])
    db.commit()

    app = FastAPI()
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(wellbeing_router, prefix="/api/v1")

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    client.cookies.set("access_token", create_access_token(1))
    client.cookies.set("csrf_token", "wellbeing-csrf")
    return engine, db, client


def test_daily_wellbeing_saves_only_filled_values_and_updates_by_date():
    engine, db, client = create_wellbeing_client()
    target_date = date.today().isoformat()
    url = f"/api/v1/wellbeing?date={target_date}"
    headers = {"X-CSRF-Token": "wellbeing-csrf"}
    try:
        response = client.put(
            url,
            headers=headers,
            json={
                "sleep_duration_hours": 7.5,
                "sleep_quality": 4,
                "readiness": 8,
                "fatigue": 3,
                "muscle_soreness": None,
            },
        )

        assert response.status_code == 200, response.text
        measurements = response.json()["measurements"]
        assert measurements["sleep_duration_hours"]["value"] == 7.5
        assert measurements["sleep_duration_hours"]["source"] == "manual"
        assert measurements["sleep_duration_hours"]["measured_at"].startswith(
            target_date
        )
        assert measurements["readiness"]["value"] == 8
        assert "muscle_soreness" not in measurements
        assert db.query(HealthMeasurement).count() == 4
        assert db.query(DataSource).filter_by(code="manual").count() == 1

        update = client.put(
            url,
            headers=headers,
            json={
                "readiness": 6,
                "sleep_duration_hours": 7.5,
                "sleep_onset": "23:00",
            },
        )
        assert update.status_code == 200, update.text
        updated_measurements = update.json()["measurements"]
        assert updated_measurements["readiness"]["value"] == 6
        assert updated_measurements["sleep_duration_hours"]["value"] == 7.5
        assert updated_measurements["sleep_onset"]["value"] == "23:00"
        assert "sleep_quality" not in updated_measurements
        assert "fatigue" not in updated_measurements
        assert db.query(HealthMeasurement).count() == 3

        other_user_client = TestClient(client.app)
        other_user_client.cookies.set("access_token", create_access_token(2))
        other_user_data = other_user_client.get(url)
        assert other_user_data.status_code == 200
        assert other_user_data.json()["measurements"] == {}
    finally:
        client.close()
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_daily_wellbeing_requires_a_value_and_validates_measurement_ranges():
    engine, db, client = create_wellbeing_client()
    url = f"/api/v1/wellbeing?date={date.today().isoformat()}"
    headers = {"X-CSRF-Token": "wellbeing-csrf"}
    try:
        empty_response = client.put(url, headers=headers, json={})
        invalid_response = client.put(
            url,
            headers=headers,
            json={"readiness": 11},
        )

        assert empty_response.status_code == 422
        assert invalid_response.status_code == 422
        assert db.query(HealthMeasurement).count() == 0
    finally:
        client.close()
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
