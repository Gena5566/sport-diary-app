import logging
import threading
from unittest.mock import MagicMock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.models.models import GarminConnection, User
from app.services import garmin_orchestrator as orchestrator


def test_sync_status_and_lock_state_are_scoped_per_user(monkeypatch, caplog):
    class ActivityService:
        def __init__(self, db, user_id):
            self.user_id = user_id

        def sync_activities(self):
            if self.user_id == 1:
                raise RuntimeError("private Garmin provider details")
            return {
                "status": "success",
                "user_id": self.user_id,
                "details_errors": ["private activity details"],
            }

    class DailyService:
        def __init__(self, db, user_id):
            self.user_id = user_id

        def sync_daily_metrics(self):
            return {"status": "success", "user_id": self.user_id}

    monkeypatch.setattr(orchestrator, "GarminSyncService", ActivityService)
    monkeypatch.setattr(orchestrator, "GarminDailySyncService", DailyService)
    db = MagicMock()

    with caplog.at_level(logging.ERROR):
        user_one_result = orchestrator.run_garmin_sync(db, user_id=1)
    user_two_result = orchestrator.run_garmin_sync(db, user_id=2)

    assert user_one_result["status"] == "partial"
    assert user_one_result["errors"] == [{
        "component": "activities",
        "message": orchestrator._SAFE_ERROR,
    }]
    assert "private Garmin provider details" not in str(user_one_result)
    assert "private Garmin provider details" in caplog.text

    assert user_two_result["status"] == "success"
    assert user_two_result["activities"]["details_errors"] == [
        orchestrator._SAFE_ERROR
    ]
    assert user_two_result["user_id"] == 2
    assert orchestrator.get_sync_status(1)["status"] == "partial"
    assert orchestrator.get_sync_status(2)["status"] == "success"
    assert orchestrator.get_sync_status(3)["status"] == "idle"


def test_scheduler_uses_kyiv_timezone():
    from app.services.sync_scheduler import KYIV_TZ

    assert KYIV_TZ.key == "Europe/Kyiv"


def test_auto_sync_runs_only_enabled_users_at_configured_time_once(monkeypatch):
    from datetime import datetime
    from zoneinfo import ZoneInfo

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(bind=engine)
    db = session_factory()
    db.add_all([
        User(id=user_id, email=f"user{user_id}@example.test", hashed_password="x")
        for user_id in range(1, 5)
    ])
    db.flush()
    db.add_all([
        GarminConnection(
            user_id=1,
            encrypted_credentials="encrypted",
            auto_sync_enabled=True,
            auto_sync_time_1="07:00",
            auto_sync_time_2="22:00",
        ),
        GarminConnection(
            user_id=2,
            encrypted_credentials="encrypted",
            auto_sync_enabled=False,
            auto_sync_time_1="07:00",
            auto_sync_time_2="22:00",
        ),
        GarminConnection(
            user_id=3,
            encrypted_credentials="encrypted",
            auto_sync_enabled=True,
            auto_sync_time_1="08:00",
            auto_sync_time_2="21:00",
        ),
        GarminConnection(
            user_id=4,
            encrypted_credentials="   ",
            auto_sync_enabled=True,
            auto_sync_time_1="07:00",
            auto_sync_time_2="22:00",
        ),
    ])
    db.commit()
    monkeypatch.setattr(orchestrator, "SessionLocal", session_factory)
    synchronized_users = []
    monkeypatch.setattr(
        orchestrator,
        "run_garmin_sync_with_session",
        lambda user_id: synchronized_users.append(user_id)
        or {"user_id": user_id, "status": "success"},
    )
    run_at = datetime(2026, 1, 2, 7, 0, tzinfo=ZoneInfo("Europe/Kyiv"))
    second_run_at = datetime(2026, 1, 2, 22, 0, tzinfo=ZoneInfo("Europe/Kyiv"))

    try:
        first_result = orchestrator.run_due_configured_users_garmin_sync(run_at)
        second_result = orchestrator.run_due_configured_users_garmin_sync(run_at)
        evening_result = orchestrator.run_due_configured_users_garmin_sync(
            second_run_at
        )
        repeated_evening_result = orchestrator.run_due_configured_users_garmin_sync(
            second_run_at
        )
        saved_slot = db.query(GarminConnection).filter_by(user_id=1).one()
        assert saved_slot.last_auto_sync_slot == "2026-01-02 22:00"
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()

    assert first_result == [{"user_id": 1, "status": "success"}]
    assert second_result == []
    assert evening_result == [{"user_id": 1, "status": "success"}]
    assert repeated_evening_result == []
    assert synchronized_users == [1, 1]


def test_sync_locks_are_independent_per_user(monkeypatch):
    user_one_started = threading.Event()
    release_user_one = threading.Event()

    class ActivityService:
        def __init__(self, db, user_id):
            self.user_id = user_id

        def sync_activities(self):
            if self.user_id == 1:
                user_one_started.set()
                assert release_user_one.wait(timeout=5)
            return {"status": "success"}

    class DailyService:
        def __init__(self, db, user_id):
            self.user_id = user_id

        def sync_daily_metrics(self):
            return {"status": "success"}

    monkeypatch.setattr(orchestrator, "GarminSyncService", ActivityService)
    monkeypatch.setattr(orchestrator, "GarminDailySyncService", DailyService)
    db = MagicMock()
    worker = threading.Thread(
        target=orchestrator.run_garmin_sync,
        kwargs={"db": db, "user_id": 1},
    )
    worker.start()

    try:
        assert user_one_started.wait(timeout=5)
        assert orchestrator.run_garmin_sync(db, user_id=2)["status"] == "success"
        with pytest.raises(orchestrator.GarminSyncAlreadyRunning):
            orchestrator.run_garmin_sync(db, user_id=1)
    finally:
        release_user_one.set()
        worker.join(timeout=5)

    assert not worker.is_alive()
