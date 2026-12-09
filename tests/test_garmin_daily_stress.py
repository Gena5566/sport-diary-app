from datetime import date
from types import SimpleNamespace
from unittest.mock import Mock

from app.services.garmin_daily_sync_service import GarminDailySyncService


def make_service():
    api = Mock()
    api.get_all_day_stress.return_value = {
        "calendarDate": "2026-11-20",
        "avgStressLevel": 37,
        "maxStressLevel": 72,
    }

    garmin = SimpleNamespace(api=api)

    service = GarminDailySyncService(
        db=Mock(),
        garmin_service=garmin,
        user_id=1,
    )

    return service, api


def test_stress_uses_supported_garmin_endpoint():
    service, api = make_service()
    day = date(2026, 11, 20)

    payload, error = service._cached_call("stress", day)

    assert error is None
    assert payload["avgStressLevel"] == 37
    api.get_all_day_stress.assert_called_once_with("2026-11-20")


def test_stress_parser_reads_avg_stress_level():
    service, api = make_service()
    day = date(2026, 11, 20)

    values, error = service._values_for_metric("daily_stress", day)

    assert error is None
    assert values == {"average_stress_level": 37}
    api.get_all_day_stress.assert_called_once_with("2026-11-20")


def test_stress_request_is_cached_per_day():
    service, api = make_service()
    day = date(2026, 11, 20)

    service._cached_call("stress", day)
    service._cached_call("stress", day)

    api.get_all_day_stress.assert_called_once_with("2026-11-20")


def test_stress_parser_reads_real_garmin_response_format():
    service, api = make_service()

    api.get_all_day_stress.return_value = {
        "calendarDate": "2026-11-20",
        "maxStressLevel": 72,
        "avgStressLevel": 37,
        "stressChartValueOffset": 0,
        "stressChartYAxisOrigin": 0,
        "stressValueDescriptorsDTOList": [
            {"index": 0, "key": "timestamp"},
            {"index": 1, "key": "stress"},
        ],
        "stressValuesArray": [
            [1795125600000, 25],
            [1795125720000, 37],
            [1795125840000, 49],
        ],
    }

    values, error = service._values_for_metric(
        "daily_stress",
        date(2026, 11, 20),
    )

    assert error is None
    assert values == {"average_stress_level": 37}

    api.get_all_day_stress.assert_called_once_with("2026-11-20")
