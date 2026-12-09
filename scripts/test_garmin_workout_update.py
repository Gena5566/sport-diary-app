from app.core.database import SessionLocal
from app.models.models import Workout, DataSource
from app.services.garmin_sync_service import GarminSyncService


USER_ID = 1
ACTIVITY_ID = "24972976936"
TEST_VALUE = -999


def main():
    db = SessionLocal()
    original_calories = None
    workout_id = None

    try:
        source = (
            db.query(DataSource)
            .filter(DataSource.code == "garmin_connect")
            .first()
        )

        if not source:
            raise RuntimeError("DataSource garmin_connect не найден")

        workout = (
            db.query(Workout)
            .filter(
                Workout.owner_id == USER_ID,
                Workout.source_id == source.id,
                Workout.external_id == ACTIVITY_ID,
            )
            .first()
        )

        if not workout:
            raise RuntimeError(
                f"Тренировка {ACTIVITY_ID} не найдена"
            )

        workout_id = workout.id
        original_calories = workout.calories

        print("До теста:")
        print(f"Workout ID: {workout.id}")
        print(f"External ID: {workout.external_id}")
        print(f"Calories: {workout.calories}")

        if original_calories is None:
            raise RuntimeError(
                "У тренировки отсутствует исходное значение calories"
            )

        # Намеренно портим одно поле для проверки обновления.
        workout.calories = TEST_VALUE
        db.commit()

        print(f"\nТестовое значение записано: {TEST_VALUE}")

        # Запускаем обычную повторную синхронизацию.
        service = GarminSyncService(
            db=db,
            user_id=USER_ID,
            overlap_days=7,
        )

        result = service.sync_activities()

        print("\nРезультат синхронизации:")
        for key, value in result.items():
            print(f"{key}: {value}")

        # Повторно читаем запись из БД.
        db.expire_all()

        updated_workout = (
            db.query(Workout)
            .filter(Workout.id == workout_id)
            .first()
        )

        print("\nПосле синхронизации:")
        print(f"Calories: {updated_workout.calories}")
        print(f"Ожидалось: {original_calories}")

        if updated_workout.calories == original_calories:
            print("\nSUCCESS: поле calories восстановлено из Garmin.")
        else:
            raise AssertionError(
                "Garmin не восстановил исходное значение calories."
            )

        if result["updated_count"] < 1:
            raise AssertionError(
                "Сервис не сообщил об обновлении существующих тренировок."
            )

    except Exception as exc:
        db.rollback()

        # Если тест завершился ошибкой, не оставляем
        # намеренно испорченное значение в базе.
        if workout_id is not None and original_calories is not None:
            workout = (
                db.query(Workout)
                .filter(Workout.id == workout_id)
                .first()
            )

            if workout and workout.calories == TEST_VALUE:
                workout.calories = original_calories
                db.commit()
                print("\nИсходное значение calories восстановлено вручную.")

        print(f"\nTEST FAILED: {exc}")
        raise

    finally:
        db.close()


if __name__ == "__main__":
    main()