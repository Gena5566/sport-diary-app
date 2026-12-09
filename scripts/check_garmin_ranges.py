
from datetime import date

from app.services.garmin_service import GarminService


service = GarminService()

if not service.login():
    raise RuntimeError("Не удалось авторизоваться в Garmin Connect")

api = service.api

periods = [
    ("2023-02-16", "2023-12-31"),
    ("2024-01-01", "2024-12-31"),
    ("2025-01-01", "2025-12-31"),
    ("2026-01-01", "2026-11-07"),
]


def inspect_result(name, data):
    if not isinstance(data, list):
        print(f"  {name}: неожиданный тип {type(data).__name__}")
        return

    dates = [
        item.get("calendarDate") or item.get("date")
        for item in data
        if isinstance(item, dict)
    ]

    dates = [value for value in dates if value]

    print(f"  {name}: записей = {len(data)}")

    if dates:
        print(f"    Первая дата: {min(dates)}")
        print(f"    Последняя дата: {max(dates)}")

    if data and isinstance(data[0], dict):
        print(f"    Ключи: {list(data[0].keys())}")

        if isinstance(data[0].get("values"), dict):
            print(f"    Пример values: {data[0]['values']}")

        if isinstance(data[0].get("bodyBatteryValuesArray"), list):
            print(
                "    Точек Body Battery:",
                len(data[0]["bodyBatteryValuesArray"])
            )


for start, end in periods:
    print(f"\n{'=' * 60}")
    print(f"ПЕРИОД: {start} — {end}")
    print("=" * 60)

    requests = [
        (
            "Пульс",
            lambda: api.get_daily_heart_rate_stats(start, end),
        ),
        (
            "Стресс",
            lambda: api.get_daily_stress_stats(start, end),
        ),
        (
            "Body Battery",
            lambda: api.get_body_battery(start, end),
        ),
    ]

    for name, request in requests:
        try:
            result = request()
            inspect_result(name, result)
        except Exception as exc:
            print(f"  {name}: ОШИБКА {type(exc).__name__}: {exc}")
