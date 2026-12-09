
from datetime import date, timedelta

from app.services.garmin_service import GarminService


service = GarminService()

if not service.login():
    raise RuntimeError("Не удалось авторизоваться в Garmin Connect")

api = service.api

period_starts = [
    date(2023, 2, 16),
    date(2024, 11, 1),
    date(2026, 10, 11),
]

for start in period_starts:
    print("\n" + "=" * 60)
    print(f"Проверка от даты: {start}")
    print("=" * 60)

    # Пульс и стресс: проверяем максимальное разрешённое окно.
    end = start + timedelta(days=27)
    start_str = start.isoformat()
    end_str = end.isoformat()

    for name, request in [
        ("Пульс", lambda: api.get_daily_heart_rate_stats(start_str, end_str)),
        ("Стресс", lambda: api.get_daily_stress_stats(start_str, end_str)),
    ]:
        try:
            result = request()
            print(f"{name}: успешно, записей: {len(result)}")
            if result:
                print("  Первая запись:", result[0].get("calendarDate"))
                print("  Последняя запись:", result[-1].get("calendarDate"))
        except Exception as exc:
            print(f"{name}: ошибка {type(exc).__name__}: {exc}")

    # Body Battery: ищем максимальный рабочий интервал.
    for days in [28, 14, 7, 1]:
        bb_end = start + timedelta(days=days - 1)

        try:
            result = api.get_body_battery(
                start.isoformat(),
                bb_end.isoformat(),
            )
            print(
                f"Body Battery ({days} дн.): "
                f"успешно, записей: {len(result)}"
            )
            if result:
                print("  Первая дата:", result[0].get("date"))
                print("  Последняя дата:", result[-1].get("date"))
        except Exception as exc:
            print(
                f"Body Battery ({days} дн.): "
                f"{type(exc).__name__}: {exc}"
            )
