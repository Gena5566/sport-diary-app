from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from types import SimpleNamespace
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.models.models import (
    DataSource,
    GarminConnection,
    SyncCursor,
    SyncRun,
    User,
    Workout,
    WorkoutSegment,
    WorkoutExercise,
    ExerciseSet,
    SegmentType,
    GarminActivityDetails,
    GarminActivitySet,
)
from app.services.garmin_sync_service import (
    GarminSyncError,
    GarminSyncService,
)


# ============================================================
# TEST DATABASE
# ============================================================

@pytest.fixture
def db_session():
    """
    Отдельная SQLite in-memory база для каждого теста.
    Рабочая sql_app.db не затрагивается.
    """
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

    db = TestingSessionLocal()

    db.add(
        User(
            id=1,
            email="athlete1@example.com",
            hashed_password="test-password",
            full_name="Athlete One",
            timezone="Europe/Kyiv",
        )
    )
    db.add(
        User(
            id=2,
            email="athlete2@example.com",
            hashed_password="test-password",
            full_name="Athlete Two",
            timezone="Europe/Kyiv",
        )
    )
    db.commit()

    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


# ============================================================
# FAKE GARMIN API & SERVICE
# ============================================================

class FakeGarminAPI:
    """Имитация Garmin Connect API без сетевых запросов."""

    def __init__(
        self,
        activities=None,
        recent_activities=None,
        activity_details=None,
        weather=None,
        hr_zones=None,
        errors=None,
        activity_summaries=None,
        exercise_sets=None,
    ):
        self.activities = list(activities or [])
        self.recent_activities = (
            list(recent_activities)
            if recent_activities is not None
            else list(activities or [])
        )

        self.activity_details = (
            activity_details if activity_details is not None
            else {"activityDetailMetrics": [{"metric": "sample"}]}
        )
        self.weather = (
            weather if weather is not None
            else {"temp": 18, "humidity": 60}
        )
        self.hr_zones = (
            hr_zones if hr_zones is not None
            else {
                "hrTimeInZones": [
                    {"zoneNumber": 1, "secsInZone": 120},
                    {"zoneNumber": 2, "secsInZone": 300},
                ]
            }
        )
        self.activity_summaries = activity_summaries or {}
        self.exercise_sets = (
            exercise_sets if exercise_sets is not None
            else {"exerciseSets": []}
        )

        self.errors = errors or {}

        self.get_activities_calls = []
        self.get_activities_by_date_calls = []
        self.get_activity_details_calls = []
        self.get_activity_weather_calls = []
        self.get_activity_hr_in_timezones_calls = []
        self.get_activity_calls = []
        self.get_activity_exercise_sets_calls = []

    def get_activities(self, start=0, limit=100):
        self.get_activities_calls.append((start, limit))
        self._check_error("get_activities")
        return self.activities[start : start + limit]

    def get_activities_by_date(self, startdate, enddate):
        self.get_activities_by_date_calls.append((startdate, enddate))
        self._check_error("get_activities_by_date")
        return self.recent_activities

    def _check_error(self, method_name):
        error = self.errors.get(method_name)
        if error:
            raise RuntimeError(error)

    def get_activity(self, activity_id):
        activity_id = str(activity_id)
        self.get_activity_calls.append(activity_id)
        self._check_error("get_activity")

        if activity_id in self.activity_summaries:
            return self.activity_summaries[activity_id]

        for activity in self.activities + self.recent_activities:
            if str(activity.get("activityId")) == activity_id:
                return activity

        raise RuntimeError(f"Unknown activity: {activity_id}")

    def get_activity_exercise_sets(self, activity_id):
        self.get_activity_exercise_sets_calls.append(str(activity_id))
        self._check_error("get_activity_exercise_sets")
        return self.exercise_sets

    def get_activity_details(self, activity_id):
        self.get_activity_details_calls.append(str(activity_id))
        self._check_error("get_activity_details")
        return self.activity_details

    def get_activity_weather(self, activity_id):
        self.get_activity_weather_calls.append(str(activity_id))
        self._check_error("get_activity_weather")
        return self.weather

    def get_activity_hr_in_timezones(self, activity_id):
        self.get_activity_hr_in_timezones_calls.append(str(activity_id))
        self._check_error("get_activity_hr_in_timezones")
        return self.hr_zones


class FakeGarminService:
    """Подмена GarminService для интеграционных тестов."""

    def __init__(
        self,
        activities=None,
        recent_activities=None,
        login_result=True,
        raise_on_login=False,
        activity_details=None,
        weather=None,
        hr_zones=None,
        errors=None,
        activity_summaries=None,
        exercise_sets=None,
    ):
        self.api = None
        self.last_error = None
        self.login_result = login_result
        self.raise_on_login = raise_on_login
        self.login_calls = 0
        self.fake_api = FakeGarminAPI(
            activities=activities,
            recent_activities=recent_activities,
            activity_details=activity_details,
            weather=weather,
            hr_zones=hr_zones,
            errors=errors,
            activity_summaries=activity_summaries,
            exercise_sets=exercise_sets,
        )

    def login(self):
        self.login_calls += 1

        if self.raise_on_login:
            self.api = None
            self.last_error = "Simulated login exception"
            raise RuntimeError("Simulated login exception")

        if not self.login_result:
            self.api = None
            self.last_error = "Simulated login failure"
            return False

        self.api = self.fake_api
        return True


def _sample_activity(
    activity_id="1001",
    name="Evening Run",
    avg_speed=3.2,
    max_speed=4.5,
    distance=5000.0,
    duration=1562.0,
):
    return {
        "activityId": activity_id,
        "activityName": name,
        "activityType": {"typeKey": "running"},
        "startTimeGMT": "2026-11-18T16:00:00.0",
        "startTimeLocal": "2026-11-18T18:00:00.0",
        "duration": duration,
        "distance": distance,
        "calories": 420.0,
        "averageHR": 152.0,
        "maxHR": 176.0,
        "aerobicTrainingEffect": 3.2,
        "anaerobicTrainingEffect": 1.5,
        "averageSpeed": avg_speed,
        "maxSpeed": max_speed,
        "elevationGain": 45.0,
        "elevationLoss": 42.0,
    }


# ============================================================
# TESTS
# ============================================================

def test_create_workouts_and_save_speed_fields(db_session):
    raw_activities = [
        _sample_activity(
            activity_id="1001",
            name="Tempo Run",
            avg_speed=3.45,
            max_speed=4.85,
        ),
        _sample_activity(
            activity_id="1002",
            name="Easy Jog",
            avg_speed=2.65,
            max_speed=3.10,
        ),
    ]
    fake_garmin = FakeGarminService(activities=raw_activities)
    service = GarminSyncService(
        db=db_session,
        garmin_service=fake_garmin,
        user_id=1,
    )

    result = service.sync_activities()

    assert result["status"] == "success"
    assert result["sync_mode"] == "initial"
    assert result["fetched_count"] == 2
    assert result["imported_count"] == 2
    assert result["updated_count"] == 0
    assert result["skipped_count"] == 0

    workouts = (
        db_session.query(Workout)
        .filter(Workout.owner_id == 1)
        .order_by(Workout.external_id)
        .all()
    )
    assert len(workouts) == 2

    w1, w2 = workouts
    assert w1.external_id == "1001"
    assert w1.title == "Tempo Run"
    assert w1.avg_speed == pytest.approx(3.45)
    assert w1.max_speed == pytest.approx(4.85)

    assert w2.external_id == "1002"
    assert w2.title == "Easy Jog"
    assert w2.avg_speed == pytest.approx(2.65)
    assert w2.max_speed == pytest.approx(3.10)

    connection = (
        db_session.query(GarminConnection)
        .filter(GarminConnection.user_id == 1)
        .one()
    )
    assert connection.status == "connected"
    assert connection.last_sync_at is not None

    cursor = (
        db_session.query(SyncCursor)
        .filter(
            SyncCursor.connection_id == connection.id,
            SyncCursor.data_type == "activities",
        )
        .one()
    )
    assert cursor.last_successful_sync_at is not None

    run = db_session.query(SyncRun).one()
    assert run.status == "success"
    assert run.imported_count == 2
    assert run.updated_count == 0
    assert run.finished_at is not None


def test_update_speed_and_fields_on_existing_workout(db_session):
    initial_activity = _sample_activity(
        activity_id="2001",
        avg_speed=3.0,
        max_speed=4.0,
    )
    fake_garmin = FakeGarminService(activities=[initial_activity])
    service = GarminSyncService(
        db=db_session,
        garmin_service=fake_garmin,
        user_id=1,
    )
    first_result = service.sync_activities()
    assert first_result["imported_count"] == 1

    workout = (
        db_session.query(Workout)
        .filter(Workout.owner_id == 1, Workout.external_id == "2001")
        .one()
    )
    previous_updated_at = workout.updated_at

    updated_activity = _sample_activity(
        activity_id="2001",
        avg_speed=3.75,
        max_speed=5.20,
    )
    fake_garmin.fake_api.recent_activities = [updated_activity]

    second_result = service.sync_activities()

    assert second_result["status"] == "success"
    assert second_result["sync_mode"] == "incremental"
    assert second_result["imported_count"] == 0
    assert second_result["updated_count"] == 1

    db_session.refresh(workout)
    assert workout.avg_speed == pytest.approx(3.75)
    assert workout.max_speed == pytest.approx(5.20)
    assert workout.updated_at >= previous_updated_at


def test_repeated_sync_without_changes_does_not_increment_updated_count(
    db_session,
):
    activity = _sample_activity(
        activity_id="3001",
        avg_speed=3.1,
        max_speed=4.2,
    )
    fake_garmin = FakeGarminService(activities=[activity])
    service = GarminSyncService(
        db=db_session,
        garmin_service=fake_garmin,
        user_id=1,
    )

    service.sync_activities()
    workout = (
        db_session.query(Workout)
        .filter(Workout.owner_id == 1, Workout.external_id == "3001")
        .one()
    )
    saved_updated_at = workout.updated_at

    # Повторный запуск с точно такими же данными активности.
    fake_garmin.fake_api.recent_activities = [dict(activity)]
    repeat_result = service.sync_activities()

    assert repeat_result["status"] == "success"
    assert repeat_result["sync_mode"] == "incremental"
    assert repeat_result["fetched_count"] == 1
    assert repeat_result["imported_count"] == 0
    assert repeat_result["updated_count"] == 0
    assert repeat_result["skipped_count"] == 0

    db_session.refresh(workout)
    assert workout.avg_speed == pytest.approx(3.1)
    assert workout.max_speed == pytest.approx(4.2)
    assert workout.updated_at == saved_updated_at
    assert db_session.query(Workout).count() == 1


def test_same_garmin_activity_is_isolated_and_repeat_import_is_idempotent(
    db_session,
):
    source = DataSource(
        code="garmin_connect",
        name="Garmin Connect",
        description="Garmin Connect",
        is_active=True,
    )
    db_session.add(source)
    db_session.commit()
    db_session.refresh(source)

    foreign_workout = Workout(
        title="Other User Workout",
        status="completed",
        owner_id=2,
        source_id=source.id,
        external_id="9999",
        started_at=datetime(2026, 11, 18, 16, 0, tzinfo=timezone.utc).replace(
            tzinfo=None
        ),
    )
    db_session.add(foreign_workout)
    db_session.commit()

    conflicting_activity = _sample_activity(activity_id="9999")
    fake_garmin = FakeGarminService(activities=[conflicting_activity])
    service = GarminSyncService(
        db=db_session,
        garmin_service=fake_garmin,
        user_id=1,
    )

    first_result = service.sync_activities()

    assert first_result["status"] == "success"
    assert first_result["imported_count"] == 1
    own_workout = (
        db_session.query(Workout)
        .filter(Workout.owner_id == 1, Workout.external_id == "9999")
        .one()
    )

    second_result = service.sync_activities()
    assert second_result["status"] == "success"
    assert second_result["imported_count"] == 0
    assert second_result["updated_count"] == 0

    db_session.refresh(foreign_workout)
    assert foreign_workout.owner_id == 2
    assert foreign_workout.title == "Other User Workout"
    db_session.refresh(own_workout)
    assert own_workout.owner_id == 1
    assert own_workout.title == conflicting_activity["activityName"]
    assert (
        db_session.query(Workout)
        .filter(Workout.external_id == "9999")
        .count()
        == 2
    )

    runs = db_session.query(SyncRun).order_by(SyncRun.id).all()
    assert len(runs) == 2
    assert all(run.status == "success" for run in runs)


def test_connection_status_on_login_false_and_login_exception(db_session):
    # 1. login() возвращает False -> статус disconnected, last_sync_at остаётся None.
    fake_false = FakeGarminService(login_result=False)
    service_false = GarminSyncService(
        db=db_session,
        garmin_service=fake_false,
        user_id=1,
    )

    with pytest.raises(GarminSyncError):
        service_false.sync_activities()

    connection = (
        db_session.query(GarminConnection)
        .filter(GarminConnection.user_id == 1)
        .one()
    )
    assert connection.status == "disconnected"
    assert connection.last_sync_at is None

    # 2. Успешная синхронизация переводит статус в connected и задаёт last_sync_at.
    fake_ok = FakeGarminService(activities=[_sample_activity(activity_id="4001")])
    service_ok = GarminSyncService(
        db=db_session,
        garmin_service=fake_ok,
        user_id=1,
    )
    service_ok.sync_activities()

    db_session.refresh(connection)
    assert connection.status == "connected"
    last_good_sync = connection.last_sync_at
    assert last_good_sync is not None

    # 3. login() выбрасывает исключение -> статус снова переводится в disconnected,
    # last_sync_at не затирается.
    fake_exc = FakeGarminService(raise_on_login=True)
    service_exc = GarminSyncService(
        db=db_session,
        garmin_service=fake_exc,
        user_id=1,
    )

    with pytest.raises(GarminSyncError):
        service_exc.sync_activities()

    db_session.refresh(connection)
    assert connection.status == "disconnected"
    assert connection.last_sync_at == last_good_sync


def test_sync_saves_latest_activity_details(db_session):
    """Дополнительные ответы Garmin сохраняются в БД."""

    activity = _sample_activity(activity_id="9001")
    activity["summaryDTO"] = {
        "trainingEffect": 5.0,
        "anaerobicTrainingEffect": 1.5,
        "aerobicTrainingEffectMessage": "OVERREACHING_17",
        "anaerobicTrainingEffectMessage": "IMPROVING_ANAEROBIC_BASE_2",
    }

    activity_details = {
        "metricDescriptors": [
            {
                "metricsIndex": 0,
                "key": "directElevation",
            },
            {
                "metricsIndex": 1,
                "key": "directAirTemperature",
            },
        ],
        "activityDetailMetrics": [
            {"metrics": [567.6, 28.0]},
            {"metrics": [542.0, 17.0]},
            {"metrics": [572.2, 28.0]},
        ],
    }
    weather = {
        "temp": 18,
        "humidity": 60,
    }
    hr_zones = {
        "hrTimeInZones": [
            {"zoneNumber": 1, "secsInZone": 120},
            {"zoneNumber": 2, "secsInZone": 300},
        ]
    }

    fake_garmin = FakeGarminService(
        activities=[activity],
        activity_details=activity_details,
        weather=weather,
        hr_zones=hr_zones,
    )

    service = GarminSyncService(
        db=db_session,
        garmin_service=fake_garmin,
        user_id=1,
    )

    result = service.sync_activities()

    assert result["status"] == "success"
    assert result["details_fetched_count"] == 3
    assert result["details_error_count"] == 0

    workout = (
        db_session.query(Workout)
        .filter(Workout.external_id == "9001")
        .first()
    )
    assert workout is not None

    details = (
        db_session.query(GarminActivityDetails)
        .filter(
            GarminActivityDetails.workout_id == workout.id
        )
        .first()
    )

    assert details is not None
    assert details.aerobic_training_effect == 5.0
    assert details.anaerobic_training_effect == 1.5
    assert details.training_benefit == (
        "Аэробный: OVERREACHING_17; "
        "Анаэробный: IMPROVING_ANAEROBIC_BASE_2"
    )
    assert details.raw_activity_details == activity_details
    assert details.raw_weather == weather
    assert details.raw_hr_zones == hr_zones
    assert details.fetched_at is not None

    # Высота
    assert details.min_elevation_meters == 542.0
    assert details.max_elevation_meters == 572.2
    assert round(details.avg_elevation_meters, 1) == 560.6

    # Температура
    assert details.min_temperature_celsius == 17.0
    assert details.max_temperature_celsius == 28.0
    assert round(details.avg_temperature_celsius, 1) == 24.3

    # Время в зонах ЧСС
    assert details.hr_zone_1_seconds == 120
    assert details.hr_zone_2_seconds == 300
    assert len(details.hr_zones) == 2

    assert fake_garmin.fake_api.get_activity_details_calls == ["9001"]
    assert fake_garmin.fake_api.get_activity_weather_calls == ["9001"]
    assert fake_garmin.fake_api.get_activity_hr_in_timezones_calls == ["9001"]


def test_sync_continues_when_activity_details_request_fails(db_session):
    """Ошибка дополнительного запроса не ломает основную синхронизацию."""

    activity = _sample_activity(activity_id="9002")

    fake_garmin = FakeGarminService(
        activities=[activity],
        errors={
            "get_activity_weather": "Simulated weather error",
        },
    )

    service = GarminSyncService(
        db=db_session,
        garmin_service=fake_garmin,
        user_id=1,
    )

    result = service.sync_activities()

    assert result["status"] == "partial"
    assert result["details_status"] == "partial"
    assert result["imported_count"] == 1
    assert result["details_fetched_count"] == 2
    assert result["details_error_count"] == 1
    assert any(
        "weather" in error
        for error in result["details_errors"]
    )

    workout = (
        db_session.query(Workout)
        .filter(Workout.external_id == "9002")
        .first()
    )
    assert workout is not None

    details = (
        db_session.query(GarminActivityDetails)
        .filter(
            GarminActivityDetails.workout_id == workout.id
        )
        .first()
    )

    assert details is not None
    assert details.raw_activity_details is not None
    assert details.raw_weather is None
    assert details.raw_hr_zones is not None


def test_activity_detail_parsers_extract_metrics_and_hr_zones():
    details = SimpleNamespace()
    activity_payload = {
        "metricDescriptors": [
            {"key": "directElevation", "metricsIndex": 0},
            {"key": "directAirTemperature", "metricsIndex": 1},
        ],
        "activityDetailMetrics": [
            {"metrics": [100, 18]},
            {"metrics": [120, 20]},
            {"metrics": [110, 19]},
        ],
    }

    assert GarminSyncService._parse_activity_detail_metrics(
        details,
        activity_payload,
    )
    assert details.min_elevation_meters == 100
    assert details.max_elevation_meters == 120
    assert details.avg_elevation_meters == pytest.approx(110)
    assert details.min_temperature_celsius == 18
    assert details.max_temperature_celsius == 20
    assert details.avg_temperature_celsius == pytest.approx(19)

    hr_payload = [
        {
            "zoneNumber": 1,
            "secsInZone": 120,
            "zoneLowBoundary": 100,
        },
        {
            "zoneNumber": 2,
            "secsInZone": 300,
            "zoneLowBoundary": 120,
        },
        {
            "zoneNumber": 7,
            "secsInZone": 50,
        },
    ]

    assert GarminSyncService._parse_hr_zones(
        details, hr_payload, total_duration_seconds=600
    )
    assert details.hr_zone_1_seconds == 120
    assert details.hr_zone_2_seconds == 300
    assert details.hr_zones == [
        {
            "zone_number": 1,
            "seconds": 120,
            "low_boundary": 100,
            "percentage": 20.0,
        },
        {
            "zone_number": 2,
            "seconds": 300,
            "low_boundary": 120,
            "percentage": 50.0,
        },
    ]

def test_strength_activity_saves_garmin_active_and_rest_sets(db_session):
    """Garmin ACTIVE и REST сохраняются отдельно от пользовательских подходов."""

    activity = _sample_activity(
        activity_id="24792670484",
        name="Сил. трен.",
    )
    activity["activityType"] = {"typeKey": "strength_training"}
    activity["duration"] = 3265.973
    activity["movingDuration"] = 1315.25
    activity["summaryDTO"] = {
        "trainingEffect": 3.1,
        "anaerobicTrainingEffect": 2.3,
    }

    records = []
    active_reps = [0, 0, 0] + [6] * 30 + [7]

    active_duration = 1315.25 / 34
    rest_duration = 1950.72 / 34

    for index in range(34):
        records.append({
            "messageIndex": index * 2,
            "setType": "ACTIVE",
            "repetitionCount": active_reps[index],
            "duration": active_duration,
            "startTime": "2026-10-20T07:18:19.000Z",
            "exercises": [{
                "name": "BENCH_PRESS",
                "category": "STRENGTH",
                "probability": 99,
            }],
        })
        records.append({
            "messageIndex": index * 2 + 1,
            "setType": "REST",
            "repetitionCount": None,
            "duration": rest_duration,
            "startTime": "2026-10-20T07:19:19.000Z",
            "exercises": [],
        })

    fake_garmin = FakeGarminService(
        activities=[activity],
        exercise_sets={"activityId": "24792670484", "exerciseSets": records},
    )

    service = GarminSyncService(
        db=db_session,
        garmin_service=fake_garmin,
        user_id=1,
    )

    result = service.sync_activities()

    workout = (
        db_session.query(Workout)
        .filter(Workout.external_id == "24792670484")
        .one()
    )
    details = (
        db_session.query(GarminActivityDetails)
        .filter(GarminActivityDetails.workout_id == workout.id)
        .one()
    )
    saved_sets = (
        db_session.query(GarminActivitySet)
        .filter(GarminActivitySet.workout_id == workout.id)
        .all()
    )

    active = [item for item in saved_sets if item.set_type == "ACTIVE"]
    rest = [item for item in saved_sets if item.set_type == "REST"]

    assert result["status"] == "success"
    assert details.exercise_sets_status == "success"
    assert len(saved_sets) == 68
    assert len(active) == 34
    assert len(rest) == 34
    assert sum(item.repetition_count or 0 for item in active) == 187
    assert sum(item.duration_seconds or 0 for item in active) == pytest.approx(1315.25)
    assert sum(item.duration_seconds or 0 for item in rest) == pytest.approx(1950.72)
    assert sum(item.repetition_count == 0 for item in active) == 3
    assert {item.recognition_probability for item in active} == {0.99}
    assert active[0].raw_data["exercises"][0]["probability"] == 99
    assert fake_garmin.fake_api.get_activity_exercise_sets_calls == [
        "24792670484"
    ]

    segment = WorkoutSegment(
        workout_id=workout.id,
        segment_type=SegmentType.strength,
        name="Локальный блок",
        order_index=1,
    )
    db_session.add(segment)
    db_session.flush()
    exercise = WorkoutExercise(
        segment_id=segment.id,
        exercise_name="Локальное упражнение",
        order_index=1,
    )
    db_session.add(exercise)
    db_session.flush()
    local_set = ExerciseSet(
        workout_exercise_id=exercise.id,
        set_number=1,
        repetitions=10,
        weight_kg=30,
    )
    db_session.add(local_set)
    details.exercise_sets_status = "failed"
    db_session.commit()

    saved_indexes = {item.message_index for item in saved_sets}
    repeat_result = service.sync_activities()
    repeated_sets = (
        db_session.query(GarminActivitySet)
        .filter(GarminActivitySet.workout_id == workout.id)
        .all()
    )
    assert repeat_result["imported_count"] == 0
    assert len(repeated_sets) == 68
    assert {item.message_index for item in repeated_sets} == saved_indexes
    assert fake_garmin.fake_api.get_activity_exercise_sets_calls == [
        "24792670484",
        "24792670484",
    ]
    assert db_session.query(ExerciseSet).filter_by(
        workout_exercise_id=exercise.id
    ).count() == 1
    assert (
        db_session.query(ExerciseSet)
        .filter_by(workout_exercise_id=exercise.id)
        .one()
        .id
        == local_set.id
    )

def test_successful_resources_are_not_repeated_after_weather_failure(db_session):
    """При повторном запуске запрашивается только ресурс с ошибкой."""

    activity = _sample_activity(activity_id="9101")
    fake_garmin = FakeGarminService(
        activities=[activity],
        errors={"get_activity_weather": "Temporary weather error"},
    )

    service = GarminSyncService(
        db=db_session,
        garmin_service=fake_garmin,
        user_id=1,
    )

    first = service.sync_activities()

    assert first["details_error_count"] == 1
    assert fake_garmin.fake_api.get_activity_details_calls == ["9101"]
    assert fake_garmin.fake_api.get_activity_weather_calls == ["9101"]
    assert fake_garmin.fake_api.get_activity_hr_in_timezones_calls == ["9101"]

    fake_garmin.fake_api.errors.clear()

    second = service.sync_activities()

    assert second["status"] == "success"
    assert fake_garmin.fake_api.get_activity_details_calls == ["9101"]
    assert fake_garmin.fake_api.get_activity_weather_calls == ["9101", "9101"]
    assert fake_garmin.fake_api.get_activity_hr_in_timezones_calls == ["9101"]

    workout = (
        db_session.query(Workout)
        .filter(Workout.external_id == "9101")
        .one()
    )
    details = (
        db_session.query(GarminActivityDetails)
        .filter(GarminActivityDetails.workout_id == workout.id)
        .one()
    )

    assert details.summary_status == "success"
    assert details.activity_details_status == "success"
    assert details.weather_status == "success"
    assert details.hr_zones_status == "success"


def test_empty_successful_resource_is_not_retried(db_session):
    """Пустой список зон — успешный ответ, а не ошибка загрузки."""

    activity = _sample_activity(activity_id="9102")

    fake_garmin = FakeGarminService(
        activities=[activity],
        hr_zones=[],
    )

    service = GarminSyncService(
        db=db_session,
        garmin_service=fake_garmin,
        user_id=1,
    )

    service.sync_activities()
    service.sync_activities()

    workout = (
        db_session.query(Workout)
        .filter(Workout.external_id == "9102")
        .one()
    )
    details = (
        db_session.query(GarminActivityDetails)
        .filter(GarminActivityDetails.workout_id == workout.id)
        .one()
    )

    assert details.hr_zones_status == "success"
    assert details.hr_zones == []
    assert fake_garmin.fake_api.get_activity_hr_in_timezones_calls == [
        "9102"
    ]


def test_historical_details_are_processed_in_batches_of_twenty(db_session):
    """Пакет обрабатывается от самой новой активности к старым."""

    from datetime import timedelta

    activities = [
        _sample_activity(activity_id=str(20000 + index))
        for index in range(45)
    ]
    for index, activity in enumerate(activities):
        started_at = datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(
            days=index
        )
        activity["startTimeGMT"] = started_at.isoformat()
        activity["startTimeLocal"] = started_at.isoformat()

    activities[-1]["activityType"] = {"typeKey": "strength_training"}
    activities[-1]["duration"] = 100
    activities[-1]["movingDuration"] = 40
    strength_sets = {"exerciseSets": [
        {
            "messageIndex": 0,
            "setType": "ACTIVE",
            "repetitionCount": 8,
            "duration": 40,
            "exercises": [{"name": "BENCH_PRESS", "category": "STRENGTH"}],
        },
        {
            "messageIndex": 1,
            "setType": "REST",
            "duration": 60,
            "exercises": [],
        },
    ]}

    fake_garmin = FakeGarminService(
        activities=activities,
        exercise_sets=strength_sets,
    )
    service = GarminSyncService(
        db=db_session,
        garmin_service=fake_garmin,
        user_id=1,
    )

    first = service.sync_activities()
    second = service.sync_activities()
    third = service.sync_activities()

    assert first["status"] == "partial"
    assert second["status"] == "partial"
    assert third["status"] == "success"
    assert first["details_processed_count"] == 20
    assert first["details_pending_count"] == 25
    assert fake_garmin.fake_api.get_activity_details_calls[:20] == [
        str(activity_id)
        for activity_id in range(20044, 20024, -1)
    ]

    assert second["details_processed_count"] == 20
    assert second["details_pending_count"] == 5

    assert third["details_processed_count"] == 5
    assert third["details_pending_count"] == 0

    assert db_session.query(GarminActivityDetails).count() == 45

    assert len(fake_garmin.fake_api.get_activity_details_calls) == 45
    assert len(fake_garmin.fake_api.get_activity_weather_calls) == 45
    assert len(fake_garmin.fake_api.get_activity_hr_in_timezones_calls) == 45
    latest_strength = (
        db_session.query(Workout)
        .filter(Workout.external_id == "20044")
        .one()
    )
    latest_details = db_session.query(GarminActivityDetails).filter_by(
        workout_id=latest_strength.id
    ).one()
    latest_sets = db_session.query(GarminActivitySet).filter_by(
        workout_id=latest_strength.id
    ).all()
    assert latest_details.aerobic_training_effect == pytest.approx(3.2)
    assert latest_details.hr_zones_status == "success"
    assert latest_details.exercise_sets_status == "success"
    assert len(latest_sets) == 2


@pytest.mark.parametrize(
    "bad_records",
    [
        [None],
        [{"messageIndex": 4}, {"messageIndex": 4}],
        [{"messageIndex": 4, "duration": -1}],
        [{"messageIndex": 4, "duration": float("nan")}],
        [{"messageIndex": 4, "repetitionCount": 1.5}],
        [{"messageIndex": 4, "weight": -5}],
        [{
            "messageIndex": 4,
            "exercises": [{"probability": 100.1}],
        }],
    ],
)
def test_invalid_garmin_sets_payload_preserves_existing_sets(
    db_session,
    bad_records,
):
    source = DataSource(code="garmin_connect", name="Garmin Connect")
    db_session.add(source)
    db_session.flush()
    workout = Workout(
        owner_id=1,
        source_id=source.id,
        external_id="preserve-sets",
        title="Силовая",
        training_type="strength_training",
    )
    db_session.add(workout)
    db_session.flush()
    saved_set = GarminActivitySet(
        workout_id=workout.id,
        message_index=4,
        set_type="ACTIVE",
        repetition_count=8,
        weight=40,
        duration_seconds=30,
        raw_data={"source": "previous-valid-response"},
    )
    db_session.add(saved_set)
    db_session.commit()

    service = GarminSyncService(
        db=db_session,
        garmin_service=FakeGarminService(),
        user_id=1,
    )

    with pytest.raises(ValueError):
        service._save_garmin_exercise_sets(
            workout,
            {"exerciseSets": bad_records},
        )

    db_session.expire_all()
    preserved = (
        db_session.query(GarminActivitySet)
        .filter_by(workout_id=workout.id)
        .one()
    )
    assert preserved.message_index == 4
    assert preserved.repetition_count == 8
    assert preserved.raw_data == {"source": "previous-valid-response"}


def test_empty_garmin_sets_response_preserves_existing_sets(db_session):
    source = DataSource(code="garmin_connect", name="Garmin Connect")
    db_session.add(source)
    db_session.flush()
    workout = Workout(
        owner_id=1,
        source_id=source.id,
        external_id="empty-sets",
        title="Силовая",
        training_type="strength_training",
    )
    db_session.add(workout)
    db_session.flush()
    existing = GarminActivitySet(
        workout_id=workout.id,
        message_index=3,
        set_type="ACTIVE",
        repetition_count=8,
    )
    db_session.add(existing)
    db_session.commit()

    service = GarminSyncService(
        db=db_session,
        garmin_service=FakeGarminService(),
        user_id=1,
    )

    with pytest.raises(ValueError, match="пустой exerciseSets"):
        service._save_garmin_exercise_sets(
            workout,
            {"exerciseSets": []},
        )

    db_session.expire_all()
    preserved = db_session.query(GarminActivitySet).filter_by(
        workout_id=workout.id
    ).one()
    assert preserved.id == existing.id
    assert preserved.repetition_count == 8


def test_empty_garmin_sets_response_is_valid_when_no_saved_sets_exist(
    db_session,
):
    workout = Workout(
        owner_id=1,
        external_id="empty-sets-no-history",
        title="Силовая",
        training_type="strength_training",
    )
    db_session.add(workout)
    db_session.commit()

    service = GarminSyncService(
        db=db_session,
        garmin_service=FakeGarminService(),
        user_id=1,
    )

    assert service._save_garmin_exercise_sets(
        workout,
        {"exerciseSets": []},
    ) == 0
    assert db_session.query(GarminActivitySet).count() == 0


def test_workout_owner_is_required_by_database(db_session):
    from sqlalchemy.exc import IntegrityError

    db_session.add(Workout(
        title="Unowned workout",
        status="planned",
    ))

    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_concurrent_workout_insert_is_reconciled(db_session):
    from contextlib import contextmanager

    source = DataSource(code="garmin_connect", name="Garmin Connect")
    db_session.add(source)
    db_session.commit()
    activity = _sample_activity(activity_id="concurrent-import")
    service = GarminSyncService(
        db=db_session,
        garmin_service=FakeGarminService(),
        user_id=1,
    )
    original_begin_nested = db_session.begin_nested
    inserted_by_competitor = {"value": False}

    @contextmanager
    def begin_nested_after_competing_insert():
        if not inserted_by_competitor["value"]:
            inserted_by_competitor["value"] = True
            db_session.add(Workout(
                owner_id=1,
                source_id=source.id,
                external_id="concurrent-import",
                title="Concurrent winner",
                status="completed",
            ))
            db_session.commit()
        with original_begin_nested():
            yield

    db_session.begin_nested = begin_nested_after_competing_insert
    try:
        counts = service._save_activities(
            [activity],
            source_id=source.id,
            user_timezone="Europe/Kyiv",
        )
        db_session.commit()
    finally:
        db_session.begin_nested = original_begin_nested

    assert inserted_by_competitor["value"]
    assert counts[0] == 0
    assert counts[1] == 1
    workouts = db_session.query(Workout).filter_by(
        owner_id=1,
        source_id=source.id,
        external_id="concurrent-import",
    ).all()
    assert len(workouts) == 1
    assert workouts[0].title == activity["activityName"]


def test_failed_activity_page_does_not_advance_cursor(db_session):
    fake_garmin = FakeGarminService(
        errors={"get_activities": "page request failed"},
    )
    service = GarminSyncService(
        db=db_session,
        garmin_service=fake_garmin,
        user_id=1,
    )

    with pytest.raises(GarminSyncError):
        service.sync_activities()

    connection = (
        db_session.query(GarminConnection)
        .filter_by(user_id=1)
        .one()
    )
    assert (
        db_session.query(SyncCursor)
        .filter_by(connection_id=connection.id, data_type="activities")
        .first()
        is None
    )
    assert db_session.query(Workout).count() == 0
    run = db_session.query(SyncRun).one()
    assert run.status == "failed"


def test_failed_workout_commit_does_not_advance_cursor(db_session):
    from sqlalchemy import event

    failed = {"value": False}

    def fail_before_workout_flush(session, flush_context, instances):
        if not failed["value"] and any(
            isinstance(item, Workout) for item in session.new
        ):
            failed["value"] = True
            raise RuntimeError("simulated workout save failure")

    event.listen(db_session, "before_flush", fail_before_workout_flush)
    service = GarminSyncService(
        db=db_session,
        garmin_service=FakeGarminService(
            activities=[_sample_activity(activity_id="commit-failure")]
        ),
        user_id=1,
    )

    try:
        with pytest.raises(GarminSyncError):
            service.sync_activities()
    finally:
        event.remove(db_session, "before_flush", fail_before_workout_flush)

    connection = db_session.query(GarminConnection).filter_by(user_id=1).one()
    assert db_session.query(Workout).count() == 0
    assert (
        db_session.query(SyncCursor)
        .filter_by(connection_id=connection.id, data_type="activities")
        .first()
        is None
    )


def test_details_commit_failure_returns_partial_and_retries_without_losing_cursor(
    db_session,
):
    from sqlalchemy import event

    fake_garmin = FakeGarminService(
        activities=[_sample_activity(activity_id="details-commit-failure")],
    )
    service = GarminSyncService(
        db=db_session,
        garmin_service=fake_garmin,
        user_id=1,
    )
    failed = {"value": False}

    def fail_details_commit(session):
        if failed["value"]:
            return
        if any(
            isinstance(item, GarminActivityDetails)
            and item.activity_details_status == "success"
            for item in session.dirty
        ):
            failed["value"] = True
            raise RuntimeError("simulated details commit failure")

    event.listen(db_session, "before_commit", fail_details_commit)
    try:
        first = service.sync_activities()
    finally:
        event.remove(db_session, "before_commit", fail_details_commit)

    assert first["status"] == "partial"
    assert first["details_error_count"] >= 1
    assert first["details_pending_count"] == 1
    workout = db_session.query(Workout).filter_by(
        external_id="details-commit-failure",
        owner_id=1,
    ).one()
    details_count = db_session.query(GarminActivityDetails).filter_by(
        workout_id=workout.id,
    ).count()
    assert details_count == 0
    connection = db_session.query(GarminConnection).filter_by(user_id=1).one()
    cursor = db_session.query(SyncCursor).filter_by(
        connection_id=connection.id,
        data_type="activities",
    ).one()
    assert cursor.last_successful_sync_at is not None

    second = service.sync_activities()
    assert second["status"] == "success"
    assert second["details_pending_count"] == 0
    details = db_session.query(GarminActivityDetails).filter_by(
        workout_id=workout.id,
    ).one()
    assert details.activity_details_status == "success"


def test_unattempted_activities_have_priority_over_old_failures(db_session):
    """Новые активности не блокируются старыми ошибочными записями."""

    from datetime import timedelta

    activities = [
        _sample_activity(activity_id=str(30000 + index))
        for index in range(10)
    ]

    fake_garmin = FakeGarminService(activities=activities)
    service = GarminSyncService(
        db=db_session,
        garmin_service=fake_garmin,
        user_id=1,
    )

    source = service._get_or_create_data_source()
    service._save_activities(
        raw_activities=activities,
        source_id=source.id,
        user_timezone="Europe/Kyiv",
    )
    db_session.commit()

    workouts = (
        db_session.query(Workout)
        .filter(Workout.source_id == source.id)
        .order_by(Workout.external_id.asc())
        .all()
    )

    old_attempt = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(
        days=10
    )

    # Первые пять активностей уже имеют одну старую ошибку.
    for workout in workouts[:5]:
        details = GarminActivityDetails(
            workout_id=workout.id,
            summary_status="success",
            activity_details_status="failed",
            activity_details_attempted_at=old_attempt,
            activity_details_error="Old temporary error",
            weather_status="success",
            hr_zones_status="success",
            exercise_sets_status="not_applicable",
        )
        db_session.add(details)

    db_session.commit()

    # Имитируем уже авторизованный Fake API.
    fake_garmin.api = fake_garmin.fake_api

    result = service._sync_activity_details_batch(
        source_id=source.id,
        raw_activities=activities,
        batch_size=5,
    )

    expected_new_ids = [str(30005 + index) for index in range(5)]

    assert result["processed_count"] == 5
    assert result["pending_count"] == 5

    # Первыми обрабатываются свежие активности без предыдущих попыток.
    assert fake_garmin.fake_api.get_activity_details_calls == list(
        reversed(expected_new_ids)
    )

    # Старые ошибочные активности не заняли пакет.
    old_details = (
        db_session.query(GarminActivityDetails)
        .join(Workout)
        .filter(Workout.external_id.in_(
            [str(30000 + index) for index in range(5)]
        ))
        .all()
    )
    assert len(old_details) == 5
    assert all(item.activity_details_status == "failed" for item in old_details)


def test_initial_sync_fetches_all_activity_pages(db_session):
    """Первичная синхронизация загружает все страницы истории."""

    activities = [
        _sample_activity(
            activity_id=str(50001 + index),
            name=f"Historical Activity {index + 1}",
        )
        for index in range(5)
    ]

    fake_garmin = FakeGarminService(activities=activities)

    service = GarminSyncService(
        db=db_session,
        garmin_service=fake_garmin,
        user_id=1,
        page_size=2,
    )

    result = service.sync_activities()

    assert result["status"] == "success"
    assert result["sync_mode"] == "initial"
    assert result["fetched_count"] == 5
    assert result["imported_count"] == 5

    assert fake_garmin.fake_api.get_activities_calls == [
        (0, 2),
        (2, 2),
        (4, 2),
    ]

    workouts = (
        db_session.query(Workout)
        .filter(Workout.owner_id == 1)
        .all()
    )

    assert len(workouts) == 5
    assert {
        workout.external_id for workout in workouts
    } == {
        str(50001 + index) for index in range(5)
    }


def test_activity_sync_page_imports_only_one_bounded_page(db_session):
    activities = [
        _sample_activity(activity_id="52001", name="Activity One"),
        _sample_activity(activity_id="52002", name="Activity Two"),
    ]
    fake_garmin = FakeGarminService(activities=activities)
    service = GarminSyncService(
        db=db_session,
        garmin_service=fake_garmin,
        user_id=1,
    )

    first = service.sync_activities_page(
        offset=0,
        page_size=1,
        details_batch_size=1,
    )
    second = service.sync_activities_page(
        offset=first["next_offset"],
        page_size=1,
        details_batch_size=1,
    )
    final = service.sync_activities_page(
        offset=second["next_offset"],
        page_size=1,
        details_batch_size=1,
    )

    assert first["complete"] is False
    assert first["fetched_count"] == 1
    assert second["complete"] is False
    assert second["fetched_count"] == 1
    assert final["complete"] is True
    assert final["fetched_count"] == 0
    assert fake_garmin.fake_api.get_activities_calls == [
        (0, 1),
        (1, 1),
        (2, 1),
    ]
    assert db_session.query(Workout).filter_by(owner_id=1).count() == 2
    assert db_session.query(SyncCursor).filter_by(
        data_type="activities",
    ).count() == 1


def test_incremental_sync_fetches_all_activities_since_last_sync(
    db_session,
):
    """Инкрементальная синхронизация получает все активности периода."""

    fake_garmin = FakeGarminService(activities=[])

    service = GarminSyncService(
        db=db_session,
        garmin_service=fake_garmin,
        user_id=1,
    )

    # Создаём соединение и курсор первой синхронизацией.
    initial_result = service.sync_activities()

    assert initial_result["sync_mode"] == "initial"

    connection = (
        db_session.query(GarminConnection)
        .filter(GarminConnection.user_id == 1)
        .one()
    )

    cursor = (
        db_session.query(SyncCursor)
        .filter(
            SyncCursor.connection_id == connection.id,
            SyncCursor.data_type == "activities",
        )
        .one()
    )

    # Имитируем последнюю успешную синхронизацию 10 ноября.
    cursor.last_successful_sync_at = datetime(
        2026, 11, 10, 12, 0, 0
    )
    db_session.commit()

    activities = []

    for index, day in enumerate((12, 15, 18), start=1):
        activity = _sample_activity(
            activity_id=str(51000 + index),
            name=f"Activity {index}",
        )

        activity["startTimeGMT"] = (
            f"2026-11-{day:02d}T08:00:00.0"
        )
        activity["startTimeLocal"] = (
            f"2026-11-{day:02d}T10:00:00.0"
        )

        activities.append(activity)

    fake_garmin.fake_api.recent_activities = activities

    result = service.sync_activities()

    assert result["status"] == "success"
    assert result["sync_mode"] == "incremental"
    assert result["fetched_count"] == 3
    assert result["imported_count"] == 3

    expected_end_date = datetime.now(
        ZoneInfo("Europe/Kyiv")
    ).date().isoformat()

    assert fake_garmin.fake_api.get_activities_by_date_calls == [
        ("2026-11-03", expected_end_date)
    ]

    assert db_session.query(Workout).filter(
        Workout.owner_id == 1
    ).count() == 3

    # Повторная загрузка тех же активностей не создаёт дубликатов.
    repeat_result = service.sync_activities()

    assert repeat_result["status"] == "success"
    assert repeat_result["sync_mode"] == "incremental"
    assert repeat_result["imported_count"] == 0
    assert repeat_result["updated_count"] == 0

    assert db_session.query(Workout).filter(
        Workout.owner_id == 1
    ).count() == 3
