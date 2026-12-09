
"""Сервис подготовки последних метрик Garmin для API и frontend."""

import logging
from datetime import date
from typing import Any

from app.repositories.garmin_metrics_repo import GarminMetricsRepository

logger = logging.getLogger(__name__)


class GarminMetricsService:
    """Сервис чтения и форматирования последних сохранённых метрик Garmin."""

    def __init__(self, metrics_repo: GarminMetricsRepository | None = None):
        self._metrics_repo = metrics_repo or GarminMetricsRepository()

    def get_user_metrics(
        self,
        user_id: int,
        target_date: date | None = None,
    ) -> dict[str, Any]:
        """
        Получает последние сохранённые показатели пользователя.

        target_date оставлен для обратной совместимости,
        но не ограничивает выбор данных по дате.
        """
        data = self._metrics_repo.get_dashboard_metrics(
            user_id=user_id,
            target_date=target_date,
        )

        return self._format_for_frontend(data)

    @staticmethod
    def _format_for_frontend(data: dict[str, Any]) -> dict[str, Any]:
        """Возвращает структуру, совместимую со static/app.js."""

        daily = data.get("daily") or {}

        calories = daily.get("calories") or {}
        heart_rate = daily.get("heart_rate") or {}
        sleep = daily.get("sleep") or {}

        return {
            "date": data.get("date"),
            "received_at": data.get("received_at") or {},
            "daily_date": data.get("daily_date"),
            "sleep_date": data.get("sleep_date"),
            "activity_date": data.get("activity_date"),
            "source": data.get("source"),
            "status": data.get("status"),
            "status_message": data.get("status_message"),

            "daily": {
                "steps": daily.get("steps"),

                "calories": {
                    "total": calories.get("total"),
                    "active": calories.get("active"),
                    "basal": calories.get("basal"),
                },

                "heart_rate": {
                    "resting": heart_rate.get("resting"),
                    "average": heart_rate.get("average"),
                    "minimum": heart_rate.get("minimum"),
                    "maximum": heart_rate.get("maximum"),
                },

                "sleep": {
                    "hours": sleep.get("hours"),
                    "deep_hours": sleep.get("deep_hours"),
                    "light_hours": sleep.get("light_hours"),
                    "rem_hours": sleep.get("rem_hours"),
                    "awake_hours": sleep.get("awake_hours"),
                    "score": sleep.get("score"),
                } if sleep else None,

                "stress": daily.get("stress"),
            },

            "last_activity": data.get("last_activity"),
            "coverage": data.get("coverage"),
        }


garmin_metrics_service = GarminMetricsService()

