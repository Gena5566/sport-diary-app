
from datetime import date
from inspect import signature

from app.services.garmin_service import GarminService


service = GarminService()

if not service.login():
    raise RuntimeError("Не удалось авторизоваться в Garmin Connect")

api = service.api

# Контрольные даты: начало истории, промежуточная дата и последние данные.
dates = [
    "2023-02-16",
    "2024-11-05",
    "2026-11-05",
]


def describe(name, data):
    print(f"\n  {name}:")

    if data is None:
        print("    Нет данных (None)")
    elif isinstance(data, dict):
        print(f"    Тип: dict")
        print(f"    Ключи: {list(data.keys())}")

        dto = data.get("dailySleepDTO")
        if isinstance(dto, dict):
            print(f"    dailySleepDTO: {list(dto.keys())}")

    elif isinstance(data, list):
        print(f"    Тип: list, записей: {len(data)}")

        if data and isinstance(data[0], dict):
            print(f"    Ключи первой записи: {list(data[0].keys())}")

            values = data[0].get("values")
            if isinstance(values, dict):
                print(f"    values: {values}")

            battery = data[0].get("bodyBatteryValuesArray")
            if isinstance(battery, list):
                print(f"    Точек Body Battery: {len(battery)}")
    else:
        print(f"    Тип: {type(data).__name__}, значение: {data}")


methods = [
    "get_stats",
    "get_daily_sleep",
    "get_daily_heart_rate_stats",
    "get_daily_stress_stats",
    "get_body_battery",
    "get_hrv_data",
]

print("Доступные методы и сигнатуры:")
for name in methods:
    method = getattr(api, name, None)
    if method:
        print(f"{name}{signature(method)}")
    else:
        print(f"{name}: отсутствует")


for target in dates:
    print("\n" + "=" * 65)
    print(f"ПРОВЕРКА ДАТЫ: {target}")
    print("=" * 65)

    checks = [
        (
            "Статистика",
            lambda: api.get_stats(target),
        ),
        (
            "Сон",
            lambda: api.get_daily_sleep(target),
        ),
        (
            "Пульс",
            lambda: api.get_daily_heart_rate_stats(target, target),
        ),
        (
            "Стресс",
            lambda: api.get_daily_stress_stats(target, target),
        ),
        (
            "Body Battery",
            lambda: api.get_body_battery(target, target),
        ),
        (
            "HRV",
            lambda: api.get_hrv_data(target),
        ),
    ]

    for name, request in checks:
        try:
            result = request()
            describe(name, result)
        except Exception as exc:
            print(f"\n  {name}: ОШИБКА {type(exc).__name__}: {exc}")
