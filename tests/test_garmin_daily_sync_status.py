
from datetime import date, datetime
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.services.garmin_daily_sync_service import (
    GarminDailySyncService,
    GarminDailySyncError,
)


class FakeGarminService:
    """Изолированная замена GarminService — без сетевых запросов."""

    def __init__(self, login_result=True, api_available=True):
        self.login_result = login_result
        self.api = object() if api_available else None
        self.login_calls = 0

    def login(self):
        self.login_calls += 1
        return self.login_result


@pytest.fixture
def setup_service():
    db = MagicMock()
    garmin = FakeGarminService()

    service = GarminDailySyncService(
        db=db,
        garmin_service=garmin,
        user_id=1,
    )

    connection = SimpleNamespace(
        id=10,
        status="connected",
        last_sync_at=None,
        updated_at=None,
    )

    source = SimpleNamespace(id=20)
    user = SimpleNamespace(timezone="Europe/Kyiv")

    # Исключаем обращения к реальной БД.
    service._get_user = lambda: user
    service._get_or_create_source = lambda: source
    service._get_or_create_connection = lambda: connection

    return service, db, garmin, connection


def mock_metric_results(service, statuses):
    """Подменяет синхронизацию метрик готовыми результатами."""

    results = iter(statuses)

    def fake_sync_one_metric(
        metric_type,
        source,
        connection,
        user_timezone,
    ):
        return {
            "data_type": metric_type,
            "status": next(results),
        }

    service._sync_one_metric = fake_sync_one_metric


def test_all_metrics_success_updates_last_sync(setup_service):
    service, db, garmin, connection = setup_service

    mock_metric_results(
        service,
        ["success", "success", "success", "success", "success"],
    )

    result = service.sync_daily_metrics()

    assert result["status"] == "success"
    assert connection.status == "connected"
    assert connection.last_sync_at is not None
    assert connection.updated_at == connection.last_sync_at

    assert garmin.login_calls == 1
    assert len(result["metrics"]) == 5
    db.commit.assert_called_once()


def test_partial_sync_updates_last_sync(setup_service):
    service, db, garmin, connection = setup_service

    mock_metric_results(
        service,
        ["success", "failed", "success", "success", "success"],
    )

    result = service.sync_daily_metrics()

    assert result["status"] == "partial"
    assert connection.status == "connected"
    assert connection.last_sync_at is not None

    assert garmin.login_calls == 1
    assert len(result["metrics"]) == 5
    db.commit.assert_called_once()


def test_all_metrics_failed_does_not_update_last_sync(setup_service):
    service, db, garmin, connection = setup_service

    previous_sync = datetime(2026, 11, 18, 12, 0, 0)
    connection.last_sync_at = previous_sync

    mock_metric_results(
        service,
        ["failed", "failed", "failed", "failed", "failed"],
    )

    result = service.sync_daily_metrics()

    assert result["status"] == "failed"
    assert connection.last_sync_at == previous_sync

    assert garmin.login_calls == 1
    assert len(result["metrics"]) == 5

    # Итоговый блок не должен сохранять новую дату синхронизации.
    db.commit.assert_not_called()


def test_login_failure_disconnects_without_updating_last_sync(
    setup_service,
):
    service, db, garmin, connection = setup_service

    previous_sync = datetime(2026, 11, 18, 12, 0, 0)
    connection.last_sync_at = previous_sync

    connection.status = "connected"

    garmin.login_result = False

    with pytest.raises(GarminDailySyncError):
        service.sync_daily_metrics()

    assert connection.status == "disconnected"
    assert connection.last_sync_at == previous_sync
    assert connection.updated_at is not None

    assert garmin.login_calls == 1
    db.commit.assert_called_once()


def test_login_exception_disconnects_without_updating_last_sync(
    setup_service,
):
    service, db, garmin, connection = setup_service

    previous_sync = datetime(2026, 11, 18, 12, 0, 0)
    connection.last_sync_at = previous_sync

    login_error = RuntimeError("Garmin auth unavailable")
    garmin.login = MagicMock(side_effect=login_error)

    with pytest.raises(
        GarminDailySyncError,
        match="Ошибка авторизации Garmin Connect: Garmin auth unavailable",
    ) as exc_info:
        service.sync_daily_metrics()

    assert exc_info.value.__cause__ is login_error
    assert connection.status == "disconnected"
    assert connection.last_sync_at == previous_sync
    assert connection.updated_at is not None
    db.commit.assert_called_once()


def test_saving_unchanged_daily_values_preserves_updated_at(setup_service):
    service, db, _, _ = setup_service
    previous_updated_at = datetime(2026, 11, 18, 12, 0, 0)
    row = SimpleNamespace(
        steps=12000,
        updated_at=previous_updated_at,
    )
    db.query.return_value.filter.return_value.first.return_value = row

    result = service._save_daily_values(
        source_id=20,
        day=date(2026, 11, 18),
        values={"steps": 12000},
    )

    assert result == (0, 0)
    assert row.updated_at == previous_updated_at
    db.commit.assert_called_once()


def test_saving_changed_daily_values_updates_timestamp(
    setup_service,
    monkeypatch,
):
    service, db, _, _ = setup_service
    previous_updated_at = datetime(2026, 11, 18, 12, 0, 0)
    changed_at = datetime(2026, 11, 19, 12, 0, 0)
    row = SimpleNamespace(
        steps=12000,
        updated_at=previous_updated_at,
    )
    db.query.return_value.filter.return_value.first.return_value = row
    monkeypatch.setattr(
        "app.services.garmin_daily_sync_service.utc_now",
        lambda: changed_at,
    )

    result = service._save_daily_values(
        source_id=20,
        day=date(2026, 11, 18),
        values={"steps": 12500},
    )

    assert result == (0, 1)
    assert row.steps == 12500
    assert row.updated_at == changed_at
    db.commit.assert_called_once()


def test_empty_results_are_failed(setup_service):
    service, db, garmin, connection = setup_service

    previous_sync = datetime(2026, 11, 18, 12, 0, 0)
    connection.last_sync_at = previous_sync

    # Проверяем защиту от all([]) == True.
    service.METRIC_TYPES = ()

    result = service.sync_daily_metrics()

    assert result["status"] == "failed"
    assert result["metrics"] == []
    assert connection.last_sync_at == previous_sync

    assert garmin.login_calls == 1
    db.commit.assert_not_called()


def test_daily_metric_batch_passes_the_range_limit(setup_service):
    service, _, garmin, _ = setup_service
    requested = []

    def fake_sync_one_metric(
        metric_type,
        source,
        connection,
        user_timezone,
        max_days=None,
    ):
        requested.append((metric_type, max_days))
        return {
            "data_type": metric_type,
            "status": "success",
            "processed_through": None,
        }

    service._sync_one_metric = fake_sync_one_metric

    result = service.sync_daily_metric_batch("daily_steps", max_days=9)

    assert requested == [("daily_steps", 9)]
    assert result["is_complete"] is False
    assert garmin.login_calls == 1


def test_daily_metric_range_is_capped_to_requested_days(setup_service):
    service, db, _, _ = setup_service
    requested_dates = []
    start_day = date(2026, 1, 1)
    service._get_cursor = lambda connection_id, metric_type: None
    service._date_range = lambda cursor, user_timezone: (
        start_day,
        date(2026, 1, 31),
        True,
    )
    service._values_for_metric = (
        lambda metric_type, day, user_timezone: (
            requested_dates.append(day) or {},
            None,
        )
    )
    service._save_daily_values = lambda source_id, day, values: (0, 0)

    result = service._sync_one_metric(
        metric_type="daily_steps",
        source=SimpleNamespace(id=20),
        connection=SimpleNamespace(id=10),
        user_timezone="Europe/Kyiv",
        max_days=7,
    )

    assert len(requested_dates) == 7
    assert requested_dates[0] == start_day
    assert requested_dates[-1] == date(2026, 1, 7)
    assert result["end_date"] == "2026-01-07"
    assert db.commit.call_count >= 1


def test_sleep_only_sync_does_not_run_other_metrics(setup_service):
    service, db, garmin, connection = setup_service
    called_metrics = []

    def fake_sync_one_metric(
        metric_type,
        source,
        connection,
        user_timezone,
    ):
        called_metrics.append(metric_type)
        return {
            "data_type": metric_type,
            "status": "success",
            "imported_count": 3,
        }

    service._sync_one_metric = fake_sync_one_metric

    result = service.sync_daily_sleep()

    assert result["status"] == "success"
    assert result["sync_type"] == "sleep_only"
    assert result["sleep"]["data_type"] == "daily_sleep"
    assert called_metrics == ["daily_sleep"]
    assert garmin.login_calls == 1
    assert connection.last_sync_at is not None
    db.commit.assert_called_once()


def test_sleep_only_sync_stops_when_login_fails(setup_service):
    service, db, garmin, connection = setup_service
    garmin.login_result = False

    with pytest.raises(GarminDailySyncError):
        service.sync_daily_sleep()

    assert garmin.login_calls == 1
    assert connection.status == "disconnected"
    db.commit.assert_called_once()
