from app.services.garmin_service import GarminService

service = GarminService()

if not service.login():
    raise RuntimeError("Не удалось авторизоваться в Garmin Connect")

api = service.api

total = api.count_activities()

print(f"Всего тренировок в Garmin: {total}")

if total:
    latest = api.get_activities(start=0, limit=1)
    oldest = api.get_activities(start=total - 1, limit=1)

    print("\nПоследняя тренировка:")
    print(latest[0] if latest else "Нет данных")

    print("\nСамая старая тренировка:")
    print(oldest[0] if oldest else "Нет данных")