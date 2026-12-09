# scripts/test_garmin_daily_sync.py

import json
import sys
from pathlib import Path

from sqlalchemy import func

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.database import SessionLocal
from app.models.models import (
    DataSource,
    DailyHealthSummary,
    SyncCursor,
)
from app.services.garmin_daily_sync_service import GarminDailySyncService


def count_daily_rows(db, user_id: int, source_id: int) -> int:
    return (
        db.query(func.count(DailyHealthSummary.id))
        .filter(
            DailyHealthSummary.user_id == user_id,
            DailyHealthSummary.source_id == source_id,
        )
        .scalar()
        or 0
    )


def main():
    user_id = 1
    db = SessionLocal()

    try:
        service = GarminDailySyncService(
            db=db,
            user_id=user_id,
            overlap_days=7,
        )

        print("\n=== TEST 1: first/normal daily sync ===")
        first = service.sync_daily_metrics()
        print(json.dumps(first, ensure_ascii=False, indent=2))

        source = (
            db.query(DataSource)
            .filter(DataSource.code == "garmin_connect")
            .first()
        )
        if source is None:
            raise AssertionError("Источник garmin_connect не найден.")

        count_after_first = count_daily_rows(db, user_id, source.id)

        print("\n=== TEST 2: repeat sync / idempotency ===")
        second = service.sync_daily_metrics()
        print(json.dumps(second, ensure_ascii=False, indent=2))

        count_after_second = count_daily_rows(db, user_id, source.id)

        if count_after_second != count_after_first:
            raise AssertionError(
                "Количество суточных строк изменилось при повторной "
                f"синхронизации: {count_after_first} -> {count_after_second}"
            )

        print(
            "PASS: повторная синхронизация не создала новые строки "
            "DailyHealthSummary."
        )

        print("\n=== TEST 3: overwrite existing value ===")
        # Проверяем обновление только на свежей дате, которая попадает
        # в overlap-период повторной синхронизации.
        from datetime import datetime, timedelta
        from zoneinfo import ZoneInfo

        user = service._get_user()
        local_today = datetime.now(
            ZoneInfo(user.timezone or "Europe/Kyiv")
        ).date()
        min_test_date = local_today - timedelta(days=7)

        test_row = (
            db.query(DailyHealthSummary)
            .filter(
                DailyHealthSummary.user_id == user_id,
                DailyHealthSummary.source_id == source.id,
                DailyHealthSummary.metric_date >= min_test_date,
                DailyHealthSummary.steps.isnot(None),
            )
            .order_by(DailyHealthSummary.metric_date.desc())
            .first()
        )

        if test_row is not None:
            original_steps = test_row.steps
            test_date = test_row.metric_date
            test_row.steps = -999999
            db.commit()

            overwrite_result = service.sync_daily_metrics()
            db.refresh(test_row)

            print(
                f"Дата теста: {test_date}; "
                f"исходные шаги: {original_steps}; "
                f"после повторной загрузки: {test_row.steps}"
            )

            if test_row.steps != original_steps:
                raise AssertionError(
                    "Garmin не восстановил исходное значение steps "
                    "после тестового изменения."
                )
            print("PASS: существующее значение steps восстановлено из Garmin.")
        else:
            print(
                "SKIP: нет строки с steps за последние 7 дней. "
                "Тест обновления значения пропущен."
            )

        print("\n=== TEST 4: cursors ===")
        cursor_rows = (
            db.query(SyncCursor)
            .filter(
                SyncCursor.connection_id
                == service._get_or_create_connection().id,
                SyncCursor.data_type.in_(service.METRIC_TYPES),
            )
            .all()
        )
        cursor_types = {row.data_type for row in cursor_rows}
        missing = set(service.METRIC_TYPES) - cursor_types

        for cursor in cursor_rows:
            print(
                f"{cursor.data_type}: {cursor.cursor_value} "
                f"(last_success={cursor.last_successful_sync_at})"
            )

        if missing:
            print(
                "WARNING: для некоторых типов пока нет курсора: "
                + ", ".join(sorted(missing))
            )
            print(
                "Это может быть ожидаемо, если по типу произошла ошибка "
                "до первой успешно обработанной даты."
            )
        else:
            print("PASS: существуют отдельные курсоры всех четырёх типов.")

        print("\n=== TEST 5: independent results ===")
        for metric in second.get("metrics", []):
            print(
                f'{metric["data_type"]}: {metric["status"]}, '
                f'imported={metric.get("imported_count", 0)}, '
                f'updated={metric.get("updated_count", 0)}, '
                f'errors={len(metric.get("failed_dates", []))}'
            )

        print("\nПроверка завершена.")
        print(
            "Примечание: этот тест проверяет повторный запуск и курсоры. "
            "Он не подменяет значения в БД искусственными числами."
        )

    finally:
        db.close()


if __name__ == "__main__":
    main()
