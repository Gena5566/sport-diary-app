
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.models.models import (
    DataSource,
    DailyHealthSummary,
    GarminConnection,
    SleepSession,
    SyncCursor,
    User,
    Workout,
)
from app.repositories.garmin_metrics_repo import GarminMetricsRepository
from app.services.garmin_metrics_service import GarminMetricsService
from app.services.garmin_daily_sync_service import GarminDailySyncService


@pytest.fixture
def session_factory():
    """Создаёт изолированную SQLite in-memory базу для теста."""

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )

    with TestingSessionLocal() as db:
        db.add_all([
            User(
                id=1,
                email="athlete1@example.com",
                hashed_password="test-password",
                full_name="Athlete One",
                timezone="Europe/Kyiv",
            ),
            User(
                id=2,
                email="athlete2@example.com",
                hashed_password="test-password",
                full_name="Athlete Two",
                timezone="Europe/Kyiv",
            ),
        ])
        db.commit()

    try:
        yield TestingSessionLocal
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture
def garmin_source(session_factory):
    """Создаёт источник Garmin Connect."""

    with session_factory() as db:
        source = DataSource(
            code="garmin_connect",
            name="Garmin Connect",
        )
        db.add(source)
        db.commit()
        db.refresh(source)

        return source.id


def test_returns_latest_daily_metrics_ignoring_target_date(
    session_factory,
    garmin_source,
):
    """Выбираются последние дневные показатели, а не выбранная дата."""

    with session_factory() as db:
        db.add_all([
            DailyHealthSummary(
                user_id=1,
                source_id=garmin_source,
                metric_date=date(2026, 11, 18),
                steps=8000,
                total_calories=2200,
                active_calories=500,
                resting_heart_rate=55,
                average_heart_rate=70,
                minimum_heart_rate=45,
                maximum_heart_rate=140,
                average_stress_level=25,
            ),
            DailyHealthSummary(
                user_id=1,
                source_id=garmin_source,
                metric_date=date(2026, 11, 20),
                steps=12000,
                total_calories=2500,
                active_calories=700,
                resting_heart_rate=52,
                average_heart_rate=68,
                minimum_heart_rate=43,
                maximum_heart_rate=135,
                average_stress_level=22,
            ),
        ])
        db.commit()

    repository = GarminMetricsRepository(
        session_factory=session_factory
    )

    result = repository.get_dashboard_metrics(
        user_id=1,
        target_date=date(2024, 1, 1),
    )

    assert result["daily_date"] == "2026-11-20"
    assert result["date"] == "2026-11-20"

    assert result["daily"]["steps"] == 12000
    assert result["daily"]["calories"]["total"] == 2500
    assert result["daily"]["calories"]["active"] == 700
    assert result["daily"]["calories"]["basal"] == 1800

    assert result["daily"]["heart_rate"]["resting"] == 52
    assert result["daily"]["heart_rate"]["average"] == 68
    assert result["daily"]["stress"]["average"] == 22

    assert result["status"] == "success"


def test_returns_latest_sleep_session(
    session_factory,
    garmin_source,
):
    """Выбирается последняя сохранённая сессия сна."""

    with session_factory() as db:
        db.add_all([
            SleepSession(
                user_id=1,
                source_id=garmin_source,
                external_id="sleep-old",
                started_at=datetime(2026, 11, 18, 22, 0),
                ended_at=datetime(2026, 11, 19, 6, 0),
                sleep_date=date(2026, 11, 19),
                duration_seconds=8 * 3600,
                deep_sleep_seconds=2 * 3600,
                light_sleep_seconds=4 * 3600,
                rem_sleep_seconds=1 * 3600,
                awake_seconds=3600,
                sleep_score=75,
            ),
            SleepSession(
                user_id=1,
                source_id=garmin_source,
                external_id="sleep-new",
                started_at=datetime(2026, 11, 20, 23, 0),
                ended_at=datetime(2026, 11, 21, 7, 0),
                sleep_date=date(2026, 11, 21),
                duration_seconds=7 * 3600,
                deep_sleep_seconds=90 * 60,
                light_sleep_seconds=4 * 3600,
                rem_sleep_seconds=90 * 60,
                awake_seconds=0,
                sleep_score=88,
            ),
        ])
        db.commit()

    repository = GarminMetricsRepository(
        session_factory=session_factory
    )

    result = repository.get_dashboard_metrics(
        user_id=1,
        target_date=date(2024, 1, 1),
    )

    assert result["sleep_date"] == "2026-11-21"

    sleep = result["daily"]["sleep"]

    assert sleep["hours"] == 7.0
    assert sleep["deep_hours"] == 1.5
    assert sleep["light_hours"] == 4.0
    assert sleep["rem_hours"] == 1.5
    assert sleep["score"] == 88


def test_returns_latest_activity(
    session_factory,
    garmin_source,
):
    """Выбирается последняя тренировка независимо от календарной даты."""

    with session_factory() as db:
        db.add_all([
            Workout(
                owner_id=1,
                source_id=garmin_source,
                external_id="activity-old",
                title="Старая тренировка",
                training_type="running",
                started_at=datetime(2026, 11, 18, 10, 0),
                ended_at=datetime(2026, 11, 18, 11, 0),
                duration_seconds=3600,
                calories=400,
                avg_heart_rate=140,
                max_heart_rate=170,
            ),
            Workout(
                owner_id=1,
                source_id=garmin_source,
                external_id="activity-new",
                title="Последняя тренировка",
                training_type="cycling",
                started_at=datetime(2026, 11, 20, 12, 0),
                ended_at=datetime(2026, 11, 20, 13, 0),
                duration_seconds=3600,
                calories=600,
                avg_heart_rate=150,
                max_heart_rate=180,
            ),
        ])
        db.commit()

    repository = GarminMetricsRepository(
        session_factory=session_factory
    )

    result = repository.get_dashboard_metrics(
        user_id=1,
        target_date=date(2024, 1, 1),
    )

    activity = result["last_activity"]

    assert result["activity_date"] == "2026-11-20"
    assert activity["activity_id"] == "activity-new"
    assert activity["activityName"] == "Последняя тренировка"
    assert activity["activityType"]["typeKey"] == "cycling"
    assert activity["calories"] == 600


def test_received_at_uses_sync_cursors_and_sleep_creation_time(
    session_factory,
    garmin_source,
):
    received_at = datetime(2026, 11, 21, 12, 0)
    sleep_created_at = datetime(2026, 11, 21, 13, 0)

    with session_factory() as db:
        connection = GarminConnection(
            user_id=1,
            provider="garmin",
            status="connected",
        )
        db.add(connection)
        db.flush()

        db.add_all([
            DailyHealthSummary(
                user_id=1,
                source_id=garmin_source,
                metric_date=date(2026, 11, 20),
                steps=12000,
                updated_at=datetime(2026, 11, 20, 10, 0),
            ),
            SleepSession(
                user_id=1,
                source_id=garmin_source,
                external_id="sleep-received-at",
                started_at=datetime(2026, 11, 20, 22, 0),
                ended_at=datetime(2026, 11, 21, 6, 0),
                sleep_date=date(2026, 11, 21),
                created_at=sleep_created_at,
            ),
            Workout(
                owner_id=1,
                source_id=garmin_source,
                external_id="activity-received-at",
                started_at=datetime(2026, 11, 21, 9, 0),
                created_at=datetime(2026, 11, 21, 11, 0),
            ),
            *[
                SyncCursor(
                    connection_id=connection.id,
                    data_type=data_type,
                    last_successful_sync_at=received_at,
                )
                for data_type in (
                    "daily_steps",
                    "daily_calories",
                    "daily_heart_rate",
                    "daily_stress",
                    "activities",
                )
            ],
        ])
        db.commit()

    repository = GarminMetricsRepository(session_factory=session_factory)
    result = repository.get_dashboard_metrics(user_id=1)

    expected_sync_time = "2026-11-21T12:00:00+00:00"
    assert result["received_at"] == {
        "steps": expected_sync_time,
        "calories": expected_sync_time,
        "heart_rate": expected_sync_time,
        "stress": expected_sync_time,
        "sleep": "2026-11-21T13:00:00+00:00",
        "activity": expected_sync_time,
    }

    formatted = GarminMetricsService._format_for_frontend(result)
    assert formatted["received_at"] == result["received_at"]


def test_metrics_are_isolated_between_users(
    session_factory,
    garmin_source,
):
    """Данные одного пользователя не попадают другому."""

    with session_factory() as db:
        db.add_all([
            DailyHealthSummary(
                user_id=1,
                source_id=garmin_source,
                metric_date=date(2026, 11, 20),
                steps=12000,
            ),
            DailyHealthSummary(
                user_id=2,
                source_id=garmin_source,
                metric_date=date(2026, 11, 21),
                steps=5000,
            ),
        ])
        db.commit()

    repository = GarminMetricsRepository(
        session_factory=session_factory
    )

    result_user_1 = repository.get_dashboard_metrics(user_id=1)
    result_user_2 = repository.get_dashboard_metrics(user_id=2)

    assert result_user_1["daily"]["steps"] == 12000
    assert result_user_1["daily_date"] == "2026-11-20"

    assert result_user_2["daily"]["steps"] == 5000
    assert result_user_2["daily_date"] == "2026-11-21"


def test_returns_empty_result_when_garmin_source_is_missing(
    session_factory,
):
    """При отсутствии источника Garmin возвращается пустой результат."""

    repository = GarminMetricsRepository(
        session_factory=session_factory
    )

    result = repository.get_dashboard_metrics(user_id=1)

    assert result["status"] == "unavailable"
    assert result["date"] is None
    assert result["daily_date"] is None
    assert result["received_at"] == {
        "steps": None,
        "calories": None,
        "heart_rate": None,
        "stress": None,
        "sleep": None,
        "activity": None,
    }
    assert result["daily"]["steps"] is None
    assert result["last_activity"] is None
    assert result["coverage"]["daily_metrics"] is False


def test_garmin_daily_sleep_timestamp_parses_milliseconds():
    expected = datetime(2026, 11, 20, 21, 0, tzinfo=timezone.utc)
    timestamp_ms = int(expected.timestamp() * 1000)

    actual = GarminDailySyncService._parse_sleep_timestamp(
        timestamp_ms, "Europe/Kyiv"
    )

    assert actual == expected.replace(tzinfo=None)


def test_garmin_daily_sleep_timestamp_converts_timezone_aware_iso():
    actual = GarminDailySyncService._parse_sleep_timestamp(
        "2026-11-20T23:00:00+02:00", "Europe/Kyiv"
    )

    assert actual == datetime(2026, 11, 20, 21, 0)


def test_garmin_daily_sleep_parser_extracts_sleep_stages():
    day = date(2026, 11, 20)
    payload = {
        "dailySleepDTO": {
            "calendarDate": day.isoformat(),
            "sleepStartTimestampGMT": "2026-11-19T21:30:00Z",
            "sleepEndTimestampGMT": "2026-11-20T05:30:00Z",
            "sleepTimeSeconds": 25200,
            "deepSleepSeconds": 5400,
            "lightSleepSeconds": 12600,
            "remSleepSeconds": 7200,
            "awakeSleepSeconds": 1800,
            "sleepScores": {"overall": {"value": 82}},
        }
    }
    service = GarminDailySyncService(
        db=None, garmin_service=SimpleNamespace(api=None), user_id=1
    )
    service._cached_call = lambda kind, requested_day: (payload, None)

    values, error = service._sleep_values_for_day(day, "Europe/Kyiv")

    assert error is None
    assert values["started_at"] == datetime(2026, 11, 19, 21, 30)
    assert values["ended_at"] == datetime(2026, 11, 20, 5, 30)
    assert values["duration_seconds"] == 25200
    assert values["deep_sleep_seconds"] == 5400
    assert values["light_sleep_seconds"] == 12600
    assert values["rem_sleep_seconds"] == 7200
    assert values["awake_seconds"] == 1800
    assert values["sleep_score"] == 82.0


def test_garmin_daily_sleep_parser_ignores_other_calendar_date():
    day = date(2026, 11, 20)
    payload = {
        "dailySleepDTO": {
            "calendarDate": "2026-11-19",
            "sleepStartTimestampGMT": "2026-11-18T21:00:00Z",
            "sleepEndTimestampGMT": "2026-11-19T05:00:00Z",
        }
    }
    service = GarminDailySyncService(
        db=None, garmin_service=SimpleNamespace(api=None), user_id=1
    )
    service._cached_call = lambda kind, requested_day: (payload, None)

    values, error = service._sleep_values_for_day(day, "Europe/Kyiv")

    assert error is None
    assert values == {}


def test_garmin_daily_sleep_save_creates_and_updates_one_session(
    session_factory, garmin_source
):
    day = date(2026, 11, 20)
    values = {
        "started_at": datetime(2026, 11, 19, 21, 30),
        "ended_at": datetime(2026, 11, 20, 5, 30),
        "duration_seconds": 25200,
        "deep_sleep_seconds": 5400,
        "light_sleep_seconds": 12600,
        "rem_sleep_seconds": 7200,
        "awake_seconds": 1800,
        "sleep_score": 82.0,
    }

    with session_factory() as db:
        service = GarminDailySyncService(
            db=db, garmin_service=SimpleNamespace(api=None), user_id=1
        )

        assert service._save_sleep_session(garmin_source, day, values) == (1, 0)
        assert service._save_sleep_session(garmin_source, day, values) == (0, 0)

        updated_values = dict(values, duration_seconds=25500, sleep_score=85.0)
        assert service._save_sleep_session(
            garmin_source, day, updated_values
        ) == (0, 1)

        rows = db.query(SleepSession).filter(
            SleepSession.user_id == 1,
            SleepSession.source_id == garmin_source,
            SleepSession.sleep_date == day,
        ).all()

        assert len(rows) == 1
        assert rows[0].duration_seconds == 25500
        assert rows[0].sleep_score == 85.0


def test_garmin_sleep_concurrent_insert_is_reconciled(
    session_factory,
    garmin_source,
):
    from contextlib import contextmanager

    day = date(2026, 11, 20)
    values = {
        "started_at": datetime(2026, 11, 19, 21, 30),
        "ended_at": datetime(2026, 11, 20, 5, 30),
        "duration_seconds": 25200,
        "deep_sleep_seconds": 5400,
        "light_sleep_seconds": 12600,
        "rem_sleep_seconds": 7200,
        "awake_seconds": 1800,
        "sleep_score": 82.0,
    }

    with session_factory() as db:
        service = GarminDailySyncService(
            db=db,
            garmin_service=SimpleNamespace(api=None),
            user_id=1,
        )
        original_begin_nested = db.begin_nested
        competing_inserted = {"value": False}

        @contextmanager
        def begin_nested_after_competing_insert():
            if not competing_inserted["value"]:
                competing_inserted["value"] = True
                db.add(SleepSession(
                    user_id=1,
                    source_id=garmin_source,
                    external_id=f"garmin-sleep-{day.isoformat()}",
                    sleep_date=day,
                    started_at=values["started_at"],
                    ended_at=values["ended_at"],
                    duration_seconds=20000,
                    sleep_score=70,
                ))
                db.commit()
            with original_begin_nested():
                yield

        db.begin_nested = begin_nested_after_competing_insert
        try:
            result = service._save_sleep_session(
                garmin_source,
                day,
                values,
            )
        finally:
            db.begin_nested = original_begin_nested

        assert result == (0, 1)
        rows = db.query(SleepSession).filter_by(
            user_id=1,
            source_id=garmin_source,
            sleep_date=day,
        ).all()
        assert len(rows) == 1
        assert rows[0].duration_seconds == 25200
        assert rows[0].sleep_score == 82.0


def test_sleep_unique_constraint_is_scoped_to_user_and_source(
    session_factory,
    garmin_source,
):
    day = date(2026, 11, 20)
    start = datetime(2026, 11, 19, 21, 30)
    end = datetime(2026, 11, 20, 5, 30)

    with session_factory() as db:
        db.add_all([
            SleepSession(
                user_id=1, source_id=garmin_source, sleep_date=day,
                started_at=start, ended_at=end,
            ),
            SleepSession(
                user_id=2, source_id=garmin_source, sleep_date=day,
                started_at=start, ended_at=end,
            ),
        ])
        db.commit()
        db.add(SleepSession(
            user_id=1,
            source_id=garmin_source,
            sleep_date=day,
            started_at=start,
            ended_at=end,
        ))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
