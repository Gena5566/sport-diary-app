

"""Репозиторий чтения метрик Garmin из существующих ORM-таблиц."""

import logging
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models.models import (
    DataSource,
    DailyHealthSummary,
    GarminConnection,
    SleepSession,
    SyncCursor,
    Workout,
)

logger = logging.getLogger(__name__)


class GarminMetricsRepository:
    """Чтение последних сохранённых показателей Garmin Connect."""

    SOURCE_CODE = "garmin_connect"

    def __init__(self, session_factory=SessionLocal):
        self._session_factory = session_factory

    @staticmethod
    def _hours(seconds: int | None) -> float | None:
        if seconds is None:
            return None

        return round(seconds / 3600, 2)

    @staticmethod
    def _utc_iso(value: datetime | None) -> str | None:
        """Преобразует время из БД в ISO-формат с явным UTC."""
        if value is None:
            return None

        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        else:
            value = value.astimezone(timezone.utc)

        return value.isoformat()

    def get_dashboard_metrics(
        self,
        user_id: int,
        target_date: date | None = None,
    ) -> dict[str, Any]:
        """
        Получает последние сохранённые показатели Garmin.

        target_date оставлен для обратной совместимости,
        но не влияет на выбор записей.
        """

        db: Session = self._session_factory()

        try:
            source = (
                db.query(DataSource)
                .filter(DataSource.code == self.SOURCE_CODE)
                .first()
            )

            if source is None:
                return self._empty_result()

            # Получаем подключение Garmin конкретного пользователя.
            connection = (
                db.query(GarminConnection)
                .filter(GarminConnection.user_id == user_id)
                .first()
            )

            # Получаем курсоры последней успешной синхронизации.
            cursors = {}
            if connection is not None:
                cursor_rows = (
                    db.query(SyncCursor)
                    .filter(
                        SyncCursor.connection_id == connection.id,
                    )
                    .all()
                )
                cursors = {
                    cursor.data_type: cursor
                    for cursor in cursor_rows
                }

            # Последняя сохранённая дневная запись.
            daily = (
                db.query(DailyHealthSummary)
                .filter(
                    DailyHealthSummary.user_id == user_id,
                    DailyHealthSummary.source_id == source.id,
                )
                .order_by(DailyHealthSummary.metric_date.desc())
                .first()
            )

            # Последняя сохранённая запись сна.
            sleep = (
                db.query(SleepSession)
                .filter(
                    SleepSession.user_id == user_id,
                    SleepSession.source_id == source.id,
                )
                .order_by(SleepSession.started_at.desc())
                .first()
            )

            # Последняя сохранённая тренировка Garmin.
            activity = (
                db.query(Workout)
                .filter(
                    Workout.owner_id == user_id,
                    Workout.source_id == source.id,
                    Workout.started_at.isnot(None),
                )
                .order_by(Workout.started_at.desc())
                .first()
            )

            calories_total = daily.total_calories if daily else None
            calories_active = daily.active_calories if daily else None

            # В текущей модели отдельного поля для базальных калорий нет.
            # Рассчитываем их как разницу общего и активного расхода.
            calories_basal = None

            if calories_total is not None and calories_active is not None:
                calories_basal = max(
                    calories_total - calories_active,
                    0,
                )

            # Формирование данных сна.
            sleep_data = None

            if sleep is not None:
                sleep_data = {
                    "hours": self._hours(sleep.duration_seconds),
                    "deep_hours": self._hours(sleep.deep_sleep_seconds),
                    "light_hours": self._hours(sleep.light_sleep_seconds),
                    "rem_hours": self._hours(sleep.rem_sleep_seconds),
                    "awake_hours": self._hours(sleep.awake_seconds),
                    "score": sleep.sleep_score,
                }

            # Формирование данных последней активности.
            activity_data = None

            if activity is not None:
                activity_data = {
                    "activity_id": activity.external_id,
                    "activityName": (
                        activity.title
                        or activity.training_type
                        or "Тренировка"
                    ),
                    "activityType": {
                        "typeKey": activity.training_type,
                    },
                    "started_at": (
                        activity.started_at.isoformat()
                        if activity.started_at
                        else None
                    ),
                    "duration_seconds": activity.duration_seconds,
                    "calories": activity.calories,
                    "average_heart_rate": activity.avg_heart_rate,
                    "maximum_heart_rate": activity.max_heart_rate,
                }

            has_daily = daily is not None
            has_sleep = sleep is not None
            has_activity = activity is not None

            # Статус доступности последних данных.
            if has_daily:
                status = "success"
                status_message = (
                    "Последние дневные показатели Garmin загружены "
                    "из локальной базы."
                )
            elif has_sleep or has_activity:
                status = "partial"
                status_message = (
                    "Дневные показатели Garmin пока недоступны. "
                    "Показаны последние сохранённые данные."
                )
            else:
                status = "unavailable"
                status_message = (
                    "В базе данных пока нет сохранённых показателей Garmin."
                )

            # Даты независимы: дневные показатели, сон и тренировка
            # могут относиться к разным календарным дням.
            daily_date = (
                daily.metric_date.isoformat()
                if daily
                else None
            )

            sleep_date = (
                sleep.sleep_date.isoformat()
                if sleep and sleep.sleep_date
                else (
                    sleep.started_at.date().isoformat()
                    if sleep and sleep.started_at
                    else None
                )
            )

            activity_date = (
                activity.started_at.date().isoformat()
                if activity and activity.started_at
                else None
            )

            # Время последней синхронизации отдельных показателей.
            daily_received_at = {}
            daily_cursor_types = {
                "steps": "daily_steps",
                "calories": "daily_calories",
                "heart_rate": "daily_heart_rate",
                "stress": "daily_stress",
            }
            for metric_name, cursor_type in daily_cursor_types.items():
                cursor = cursors.get(cursor_type)
                sync_time = (
                    cursor.last_successful_sync_at
                    if cursor is not None
                    else None
                )

                # Запасной вариант для ранее сохранённых данных.
                if sync_time is None and daily is not None:
                    sync_time = daily.updated_at or daily.created_at

                daily_received_at[metric_name] = self._utc_iso(sync_time)

            # Время последнего сохранения данных сна.
            sleep_received_at = self._utc_iso(
                sleep.created_at if sleep is not None else None
            )

            # Время последней синхронизации тренировок.
            activity_cursor = cursors.get("activities")
            activity_sync_time = (
                activity_cursor.last_successful_sync_at
                if activity_cursor is not None
                else None
            )
            activity_received_at = self._utc_iso(activity_sync_time)

            return {
                # date оставлен для обратной совместимости.
                # Теперь он обозначает дату последних дневных показателей.
                "date": daily_date,
                "daily_date": daily_date,
                "sleep_date": sleep_date,
                "activity_date": activity_date,
                "received_at": {
                    **daily_received_at,
                    "sleep": sleep_received_at,
                    "activity": activity_received_at,
                },
                "source": "database",
                "status": status,
                "daily": {
                    "steps": daily.steps if daily else None,
                    "calories": {
                        "total": calories_total,
                        "active": calories_active,
                        "basal": calories_basal,
                    },
                    "heart_rate": {
                        "resting": (
                            daily.resting_heart_rate if daily else None
                        ),
                        "average": (
                            daily.average_heart_rate if daily else None
                        ),
                        "minimum": (
                            daily.minimum_heart_rate if daily else None
                        ),
                        "maximum": (
                            daily.maximum_heart_rate if daily else None
                        ),
                    },
                    "sleep": sleep_data,
                    "stress": {
                        "average": (
                            daily.average_stress_level if daily else None
                        ),
                    },
                },
                "last_activity": activity_data,
                "coverage": {
                    "daily_metrics": has_daily,
                    "sleep": has_sleep,
                    "activity": has_activity,
                },
                "status_message": status_message,
            }

        except Exception:
            logger.exception(
                "Ошибка чтения метрик Garmin: user_id=%s, target_date=%s",
                user_id,
                target_date,
            )
            raise

        finally:
            db.close()

    @staticmethod
    def _empty_result() -> dict[str, Any]:
        """Возвращает пустую структуру, если источник Garmin отсутствует."""

        return {
            "date": None,
            "daily_date": None,
            "sleep_date": None,
            "activity_date": None,
            "received_at": {
                "steps": None,
                "calories": None,
                "heart_rate": None,
                "stress": None,
                "sleep": None,
                "activity": None,
            },
            "source": "database",
            "status": "unavailable",
            "daily": {
                "steps": None,
                "calories": {
                    "total": None,
                    "active": None,
                    "basal": None,
                },
                "heart_rate": {
                    "resting": None,
                    "average": None,
                    "minimum": None,
                    "maximum": None,
                },
                "sleep": None,
                "stress": {
                    "average": None,
                },
            },
            "last_activity": None,
            "coverage": {
                "daily_metrics": False,
                "sleep": False,
                "activity": False,
            },
            "status_message": (
                "Источник Garmin Connect ещё не зарегистрирован "
                "в базе данных."
            ),
        }
