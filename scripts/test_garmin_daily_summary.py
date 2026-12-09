
from pprint import pprint
from datetime import date

from app.services.garmin_service import GarminService


service = GarminService()

test_dates = [
    date(2023, 2, 16),
    date(2024, 11, 5),
    date(2026, 11, 5),
]

for target_date in test_dates:
    print("\n" + "=" * 70)
    print(f"ПРОВЕРКА ДАТЫ: {target_date}")
    print("=" * 70)

    result = service.get_daily_summary(target_date)

    print("\nСТАТУС:")
    print(result.get("status"))

    print("\nПОКРЫТИЕ ДАННЫХ:")
    pprint(result.get("coverage"))

    print("\nСУТОЧНЫЕ ПОКАЗАТЕЛИ:")
    pprint(result.get("daily"))

    print("\nСУММАРНЫЕ ПОКАЗАТЕЛИ ТРЕНИРОВОК:")
    pprint(result.get("activity_totals"))

    print("\nТРЕНИРОВКИ ЗА ВЫБРАННУЮ ДАТУ:")
    pprint(result.get("activities"))

    print("\nОШИБКИ:")
    pprint(result.get("errors"))
