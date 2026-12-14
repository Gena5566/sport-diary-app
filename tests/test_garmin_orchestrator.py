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


def test_submitted_sync_returns_while_worker_runs(monkeypatch):
    worker_started = threading.Event()
    release_worker = threading.Event()
    worker_finished = threading.Event()
    user_id = 9901

    def run_sync(submitted_user_id):
        assert submitted_user_id == user_id
        worker_started.set()
        assert release_worker.wait(timeout=5)
        result = {
            "status": "success",
            "user_id": submitted_user_id,
            "errors": [],
        }
        orchestrator._store_status(submitted_user_id, result)
        worker_finished.set()
        return result

    monkeypatch.setattr(
        orchestrator,
        "run_garmin_sync_with_session",
        run_sync,
    )

    queued = orchestrator.submit_garmin_sync(user_id)
    assert queued["status"] in {"queued", "running"}
    assert worker_started.wait(timeout=2)
    with pytest.raises(orchestrator.GarminSyncAlreadyRunning):
        orchestrator.submit_garmin_sync(user_id)

    release_worker.set()
    assert worker_finished.wait(timeout=2)
    assert orchestrator.get_sync_status(user_id)["status"] == "success"


def test_persistent_sync_job_advances_through_bounded_stages(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    db = sessionmaker(bind=engine)()
    db.add(User(id=1, email="athlete@example.test", hashed_password="x"))
    db.commit()

    class ActivityService:
        def __init__(self, db, user_id):
            self.db = db
            self.user_id = user_id

        def sync_activities_page(self, offset, page_size, details_batch_size):
            assert page_size == orchestrator._ACTIVITY_PAGE_SIZE
            assert details_batch_size == orchestrator._DETAILS_BATCH_SIZE
            return {
                "status": "success",
                "complete": offset > 0,
                "next_offset": offset + page_size,
            }

        def sync_activity_details_batch(self, batch_size):
            assert batch_size == orchestrator._DETAILS_BATCH_SIZE
            return {
                "error_count": 0,
                "processed_count": 0,
                "pending_count": 0,
                "unattempted_count": 0,
            }

    class DailyService:
        METRIC_TYPES = ("steps", "sleep")

        def __init__(self, db, user_id):
            self.db = db
            self.user_id = user_id

        def sync_daily_metric_batch(self, metric_type, max_days):
            assert max_days == orchestrator._METRIC_BATCH_DAYS
            return {"status": "success", "is_complete": True}

    monkeypatch.setattr(orchestrator, "GarminSyncService", ActivityService)
    monkeypatch.setattr(orchestrator, "GarminDailySyncService", DailyService)

    try:
        created = orchestrator.create_garmin_sync_job(db, user_id=1)
        assert created["status"] == "queued"
        assert orchestrator.create_garmin_sync_job(db, user_id=1) == created

        first = orchestrator.process_garmin_sync_job(db, user_id=1)
        assert (first["status"], first["stage"], first["activity_offset"]) == (
            "running",
            "activities",
            orchestrator._ACTIVITY_PAGE_SIZE,
        )
        second = orchestrator.process_garmin_sync_job(db, user_id=1)
        assert second["stage"] == "details"
        third = orchestrator.process_garmin_sync_job(db, user_id=1)
        assert third["stage"] == "metrics"
        fourth = orchestrator.process_garmin_sync_job(db, user_id=1)
        assert fourth["status"] == "running"
        finished = orchestrator.process_garmin_sync_job(db, user_id=1)

        assert finished["status"] == "success"
        assert finished["finished_at"] is not None
        assert orchestrator.get_garmin_sync_job_status(db, 1) == finished
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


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
        User(
            id=user_id,
            email=f"user{user_id}@example.test",
            hashed_password="x",
            timezone=(
                "America/Los_Angeles" if user_id == 5 else "Europe/Kyiv"
            ),
        )
        for user_id in range(1, 6)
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
        GarminConnection(
            user_id=5,
            encrypted_credentials="encrypted",
            auto_sync_enabled=True,
            auto_sync_time_1="21:00",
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
        saved_los_angeles_slot = (
            db.query(GarminConnection).filter_by(user_id=5).one()
        )
        assert saved_slot.last_auto_sync_slot == "2026-01-02 22:00"
        assert saved_los_angeles_slot.last_auto_sync_slot == "2026-01-01 21:00"
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()

    assert first_result == [
        {"user_id": 1, "status": "success"},
        {"user_id": 5, "status": "success"},
    ]
    assert second_result == []
    assert evening_result == [{"user_id": 1, "status": "success"}]
    assert repeated_evening_result == []
    assert synchronized_users == [1, 5, 1]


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
