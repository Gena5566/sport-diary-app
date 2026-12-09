# scripts/check_garmin_daily_dates.py

import argparse
import json
import sys
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.database import SessionLocal
from app.models.models import DataSource, DailyHealthSummary
from app.services.garmin_daily_sync_service import GarminDailySyncService


TARGET_DATES = (
    date(2023, 2, 16),
    date(2026, 11, 5),
    date(2026, 11, 6),
)


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Проверка суточных показателей Garmin на трёх датах. "
            "По умолчанию работает без записи в БД."
        )
    )
    parser.add_argument(
        "--user-id",
        type=int,
        default=1,
        help="ID пользователя (по умолчанию 1).",
    )
    parser.add_argument(
        "--save",
        action="store_true",
        help="Сохранить полученные показатели в DailyHealthSummary.",
    )
    args = parser.parse_args()

    db = SessionLocal()
    try:
        service = GarminDailySyncService(
            db=db,
            user_id=args.user_id,
            overlap_days=0,
        )

        user = service._get_user()
        source = (
            db.query(DataSource)
            .filter(DataSource.code == service.SOURCE_CODE)
            .first()
        )
        if source is None:
            raise RuntimeError(
                "Источник garmin_connect отсутствует в БД. "
                "В read-only режиме скрипт не создаёт его автоматически."
            )

        if not service.garmin.login():
            raise RuntimeError("Не удалось войти в Garmin Connect.")
        if service.garmin.api is None:
            raise RuntimeError("Garmin API не инициализирован.")

        print("Режим:", "ПРОВЕРКА С СОХРАНЕНИЕМ" if args.save else "ТОЛЬКО ЧТЕНИЕ")
        print("Пользователь:", args.user_id)
        print("Часовой пояс:", user.timezone or "Europe/Kyiv")
        print("Даты:", ", ".join(d.isoformat() for d in TARGET_DATES))

        metric_types = (
            "daily_steps",
            "daily_calories",
            "daily_heart_rate",
            "daily_stress",
        )

        all_results = []

        for target_date in TARGET_DATES:
            print(f"\n===== {target_date.isoformat()} =====")
            day_result = {
                "date": target_date.isoformat(),
                "metrics": {},
            }

            for metric_type in metric_types:
                values, error = service._values_for_metric(
                    metric_type,
                    target_date,
                )

                metric_result = {
                    "status": "error" if error else (
                        "available" if values else "no_data"
                    ),
                    "values": values,
                    "error": error,
                }

                if args.save and not error and values:
                    imported, updated = service._save_daily_values(
                        source.id,
                        target_date,
                        values,
                    )
                    metric_result["saved"] = {
                        "imported_rows": imported,
                        "updated_rows": updated,
                    }

                day_result["metrics"][metric_type] = metric_result
                print(
                    f"{metric_type}: "
                    f"{json.dumps(metric_result, ensure_ascii=False)}"
                )

            all_results.append(day_result)

        if args.save:
            print("\nПроверка сохранённых строк:")
            for target_date in TARGET_DATES:
                row = (
                    db.query(DailyHealthSummary)
                    .filter(
                        DailyHealthSummary.user_id == args.user_id,
                        DailyHealthSummary.source_id == source.id,
                        DailyHealthSummary.metric_date == target_date,
                    )
                    .first()
                )
                if row is None:
                    print(f"{target_date}: строки нет (нет доступных метрик)")
                else:
                    print(
                        f"{target_date}: "
                        f"steps={row.steps}, "
                        f"total_calories={row.total_calories}, "
                        f"active_calories={row.active_calories}, "
                        f"resting_hr={row.resting_heart_rate}, "
                        f"average_hr={row.average_heart_rate}, "
                        f"min_hr={row.minimum_heart_rate}, "
                        f"max_hr={row.maximum_heart_rate}, "
                        f"stress={row.average_stress_level}"
                    )

        print("\n===== JSON RESULT =====")
        print(json.dumps(all_results, ensure_ascii=False, indent=2))

    finally:
        db.close()


if __name__ == "__main__":
    main()
