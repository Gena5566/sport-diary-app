from datetime import date
from types import SimpleNamespace
from unittest.mock import Mock

from app.services.garmin_daily_sync_service import GarminDailySyncService


def make_service():
    api = Mock()
    api.get_heart_rates.return_value = {
        "restingHeartRate": 55,
        "minHeartRate": 48,
        "maxHeartRate": 121,
        "heartRateValues": [],
    }

    garmin = SimpleNamespace(api=api)

    service = GarminDailySyncService(
        db=Mock(),
        garmin_service=garmin,
        user_id=1,
    )

    return service, api


def test_heart_rate_uses_supported_endpoint():
    service, api = make_service()

    payload, error = service._cached_call(
        "heart_rate",
        date(2026, 11, 20),
    )

    assert error is None
    assert payload["restingHeartRate"] == 55

    api.get_heart_rates.assert_called_once_with("2026-11-20")


def test_heart_rate_parser_reads_direct_payload():
    service, api = make_service()

    values, error = service._values_for_metric(
        "daily_heart_rate",
        date(2026, 11, 20),
    )

    assert error is None
    assert values == {
        "resting_heart_rate": 55,
        "minimum_heart_rate": 48,
        "maximum_heart_rate": 121,
    }

    api.get_heart_rates.assert_called_once_with("2026-11-20")


def test_heart_rate_request_is_cached():
    service, api = make_service()

    day = date(2026, 11, 20)

    service._cached_call("heart_rate", day)
    service._cached_call("heart_rate", day)

    api.get_heart_rates.assert_called_once_with("2026-11-20")

def test_heart_rate_parser_calculates_average_from_garmin_samples():
    service, api = make_service()

    api.get_heart_rates.return_value = {
        "calendarDate": "2026-11-20",
        "restingHeartRate": 52,
        "minHeartRate": 47,
        "maxHeartRate": 131,
        "heartRateValueDescriptors": [
            {"index": 0, "key": "timestamp"},
            {"index": 1, "key": "heartrate"},
        ],
        "heartRateValues": [
            [1795125600000, 60],
            [1795125720000, 70],
            [1795125840000, 80],
            [1795125960000, None],
            [1795126080000, 0],
        ],
    }

    values, error = service._values_for_metric(
        "daily_heart_rate",
        date(2026, 11, 20),
    )

    assert error is None
    assert values == {
        "resting_heart_rate": 52,
        "minimum_heart_rate": 47,
        "maximum_heart_rate": 131,
        "average_heart_rate": 70.0,
    }

    api.get_heart_rates.assert_called_once_with("2026-11-20")
