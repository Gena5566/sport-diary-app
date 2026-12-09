from datetime import date
from pprint import pprint

from app.services.garmin_service import GarminService


service = GarminService()

if not service.login():
    raise RuntimeError("Не удалось авторизоваться в Garmin Connect")

for target in [
    date(2026, 11, 5),
    date(2023, 2, 16),
]:
    print("\n" + "=" * 60)
    print(f"Проверка даты: {target}")
    print("=" * 60)

    try:
        result = service.get_daily_summary(target)
        pprint(result)

    except Exception as exc:
        print(f"ОШИБКА: {type(exc).__name__}: {exc}")
        raise