
from pprint import pprint
from pathlib import Path
from app.services.garmin_service import GarminService


TARGET_DATE = "2026-11-07"
START_DATE = "2026-11-01"
END_DATE = "2026-11-07"


def compact(data, depth=0):
    """Сокращает большие JSON-ответы, сохраняя их структуру."""

    if depth > 5:
        return f"<{type(data).__name__}>"

    if isinstance(data, list):
        result = {
            "_type": "list",
            "count": len(data),
        }

        if data:
            result["first"] = compact(data[0], depth + 1)

        if len(data) > 1:
            result["last"] = compact(data[-1], depth + 1)

        return result

    if isinstance(data, dict):
        ignored = {
            "userId",
            "ownerId",
            "userRoles",
            "imageURL",
            "profileImageUrl",
        }

        return {
            key: compact(value, depth + 1)
            for key, value in data.items()
            if key not in ignored
        }

    return data


service = GarminService()

if not service.login():
    raise RuntimeError("Не удалось авторизоваться в Garmin Connect")

api = service.api

requests = {
    "HRV": lambda: api.get_hrv_data(TARGET_DATE),

    "BODY BATTERY": lambda: api.get_body_battery(
        START_DATE, END_DATE
    ),

    "HEART RATE": lambda: api.get_daily_heart_rate_stats(
        START_DATE, END_DATE
    ),

    "STRESS": lambda: api.get_daily_stress_stats(
        START_DATE, END_DATE
    ),

    "SLEEP": lambda: api.get_daily_sleep(TARGET_DATE),

    "TRAINING READINESS": lambda: api.get_training_readiness(
        TARGET_DATE
    ),

    "TRAINING STATUS": lambda: api.get_training_status(
        TARGET_DATE
    ),

    "ACTIVITIES": lambda: api.get_activities_by_date(
        START_DATE, END_DATE
    ),

    "TRAINING LOAD": lambda: api.get_training_load_activities(
        START_DATE, END_DATE
    ),
}


for name, request in requests.items():
    print("\n" + "=" * 65)
    print(name)
    print("=" * 65)

    try:
        result = request()
        pprint(compact(result), sort_dicts=False)

    except Exception as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}")
