from datetime import date
from app.services.garmin_service import GarminService

TARGET_DATE = date(2026, 11, 20).isoformat()

service = GarminService()

print(f"Проверяем дату: {TARGET_DATE}")
print("Выполняем авторизацию через существующий tokenstore...")

if not service.login():
    print("ОШИБКА АВТОРИЗАЦИИ")
    print(service.last_error or "Причина не определена")
    raise SystemExit(1)

print("Авторизация успешна.")

methods = {
    "HEART RATE": service.api.get_heart_rates,
    "STRESS": service.api.get_all_day_stress,
}

for label, method in methods.items():
    print(f"\n===== {label} =====")

    try:
        result = method(TARGET_DATE)

        print("Тип ответа:", type(result).__name__)

        if isinstance(result, dict):
            print("Ключи верхнего уровня:", list(result.keys()))

            for key, value in result.items():
                if isinstance(value, list):
                    print(
                        f"{key}: list, элементов: {len(value)}"
                    )
                    if value and isinstance(value[0], dict):
                        print(
                            f"{key}[0] — ключи:",
                            list(value[0].keys())
                        )
                elif isinstance(value, dict):
                    print(
                        f"{key}: dict, ключи:",
                        list(value.keys())
                    )
                else:
                    print(f"{key}: {type(value).__name__}")

        elif isinstance(result, list):
            print("Количество элементов:", len(result))
            if result and isinstance(result[0], dict):
                print("Ключи первого элемента:", list(result[0].keys()))

        else:
            print("Ответ:", repr(result)[:500])

    except Exception as exc:
        print("ОШИБКА ЗАПРОСА:", type(exc).__name__, str(exc)[:500])

print("\nДиагностика завершена. База данных не изменялась.")
