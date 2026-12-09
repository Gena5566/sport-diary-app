# scripts/sync_garmin_daily_metrics.py

import json
import sys
from pathlib import Path

# Позволяет запускать файл напрямую из корня проекта.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.database import SessionLocal
from app.services.garmin_daily_sync_service import GarminDailySyncService


def main():
    db = SessionLocal()
    try:
        service = GarminDailySyncService(
            db=db,
            user_id=1,
            overlap_days=7,
        )
        result = service.sync_daily_metrics()
        print(json.dumps(result, ensure_ascii=False, indent=2))

        if result["status"] == "failed":
            raise SystemExit(1)
    finally:
        db.close()


if __name__ == "__main__":
    main()
