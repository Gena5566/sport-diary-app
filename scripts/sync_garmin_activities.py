from app.core.database import SessionLocal
from app.services.garmin_sync_service import GarminSyncService


def main():
    db = SessionLocal()

    try:
        service = GarminSyncService(
            db=db,
            user_id=1,
            page_size=100,
            overlap_days=7,
        )

        result = service.sync_activities()

        print("\nРезультат синхронизации:")
        for key, value in result.items():
            print(f"{key}: {value}")

    except Exception as exc:
        print(f"\nОшибка: {exc}")

    finally:
        db.close()


if __name__ == "__main__":
    main()