

import os
import logging
from datetime import date, datetime, timedelta
from typing import Any, Callable
from pathlib import Path

logger = logging.getLogger(__name__)

try:
    from garminconnect import Garmin
except ImportError:
    Garmin = None


class GarminService:
    def __init__(
        self,
        email: str | None = None,
        password: str | None = None,
        tokenstore: str | Path | None = None,
        token_save_callback: Callable[[], None] | None = None,
    ):
        self.email = email
        self.password = password
        self.api: Any = None
        self.last_error: str | None = None

        self.tokenstore_path = (
            Path(tokenstore).expanduser()
            if tokenstore is not None
            else None
        )
        self.token_save_callback = token_save_callback

    # =============================================================
    # Авторизация
    # =============================================================

    def login(self) -> bool:
        """Авторизация Garmin Connect с постоянным хранением токенов."""

        if Garmin is None:
            raise RuntimeError(
                "Библиотека garminconnect не установлена."
            )

        if not self.email or not self.password:
            raise RuntimeError(
                "Garmin email или password не заданы."
            )

        if self.tokenstore_path is None:
            raise RuntimeError(
                "Не задано пользовательское хранилище токенов Garmin."
            )

        try:
            # Garmin принимает как путь к JSON-файлу,
            # так и путь к каталогу с garmin_tokens.json.
            tokenstore = self.tokenstore_path

            if tokenstore.is_dir() or not tokenstore.name.endswith(".json"):
                token_file = tokenstore / "garmin_tokens.json"
                token_directory = tokenstore
            else:
                token_file = tokenstore
                token_directory = tokenstore.parent

            # Создаём защищённый каталог для токенов.
            token_directory.mkdir(
                parents=True,
                exist_ok=True,
            )
            os.chmod(token_directory, 0o700)

            # Если файл уже существует, ограничиваем доступ.
            if token_file.exists():
                os.chmod(token_file, 0o600)
                if self.token_save_callback is not None:
                    self.token_save_callback()

            self.api = Garmin(
                self.email,
                self.password,
            )

            # Библиотека самостоятельно:
            # 1. Загружает существующие токены.
            # 2. Обновляет их при необходимости.
            # 3. При отсутствии токенов выполняет авторизацию.
            # 4. Сохраняет актуальные токены в tokenstore.
            self.api.login(
                tokenstore=str(tokenstore)
            )

            # Дополнительная защита файла с токенами.
            if token_file.exists():
                os.chmod(token_file, 0o600)

            self.last_error = None
            return True

        except Exception as exc:
            self.last_error = type(exc).__name__
            logger.exception("Garmin Connect login failed")

            self.api = None
            return False

    # =============================================================
    # Безопасный вызов API
    # =============================================================

    def _safe_call(
        self,
        name: str,
        function,
        errors: dict[str, str],
    ):
        """
        Выполняет отдельный запрос Garmin API.

        Ошибка одного ресурса не прерывает получение остальных.
        """

        try:
            return function()

        except Exception as exc:
            errors[name] = f"{type(exc).__name__}: {exc}"
            logger.exception("Garmin request failed: resource=%s", name)
            return None

    # =============================================================
    # Нормализация тренировок
    # =============================================================

    @staticmethod
    def _get_activity_summary(
        activity: dict,
    ) -> dict:
        """Оставляет необходимые поля тренировки."""

        activity_type = activity.get("activityType") or {}

        if not isinstance(activity_type, dict):
            activity_type = {}

        duration = activity.get("duration")

        return {
            "activity_id": activity.get("activityId"),
            "name": activity.get("activityName"),
            "activityName": activity.get("activityName"),
            "type": activity_type.get("typeKey"),
            "activityType": activity_type,
            "date": activity.get("startTimeLocal"),
            "duration_seconds": (
                round(duration)
                if duration is not None
                else None
            ),
            "calories": activity.get("calories"),
            "average_hr": activity.get("averageHR"),
            "max_hr": activity.get("maxHR"),
            "distance": activity.get("distance"),
            "aerobic_training_effect": activity.get(
                "aerobicTrainingEffect"
            ),
            "anaerobic_training_effect": activity.get(
                "anaerobicTrainingEffect"
            ),
        }

    # =============================================================
    # Training Status
    # =============================================================

    @staticmethod
    def _get_training_status_summary(
        data: Any,
    ) -> dict | None:
        """
        Извлекает VO2 Max и показатели тренировочной нагрузки.

        Возвращает None, если Garmin не предоставил показатели.
        """

        if not isinstance(data, dict) or not data:
            return None

        result = {
            "vo2_max": None,
            "fitness_age": None,
            "weekly_training_load": None,
            "load_tunnel_min": None,
            "load_tunnel_max": None,
            "training_status_code": None,
            "load_level_trend_code": None,
        }

        # VO2 Max
        vo2_data = data.get("mostRecentVO2Max") or {}

        if isinstance(vo2_data, dict):
            vo2 = vo2_data.get("generic") or {}

            if isinstance(vo2, dict):
                result["vo2_max"] = vo2.get(
                    "vo2MaxPreciseValue"
                )
                result["fitness_age"] = vo2.get(
                    "fitnessAge"
                )

        # Training Status
        status = data.get("mostRecentTrainingStatus") or {}

        if isinstance(status, dict):
            latest = status.get(
                "latestTrainingStatusData"
            ) or {}

            if isinstance(latest, dict) and latest:
                training = next(
                    iter(latest.values()),
                    None,
                )

                if isinstance(training, dict):
                    result.update({
                        "weekly_training_load":
                            training.get("weeklyTrainingLoad"),

                        "load_tunnel_min":
                            training.get("loadTunnelMin"),

                        "load_tunnel_max":
                            training.get("loadTunnelMax"),

                        "training_status_code":
                            training.get("trainingStatus"),

                        "load_level_trend_code":
                            training.get("loadLevelTrend"),
                    })

        if all(
            value is None
            for value in result.values()
        ):
            return None

        return result

    # =============================================================
    # Основной метод получения суточной статистики
    # =============================================================

    def get_daily_summary(
        self,
        target_date: date | None = None,
    ) -> dict[str, Any]:
        """
        Получает суточные показатели и тренировки Garmin.

        Важно:
        - суточная статистика отделена от тренировок;
        - калории тренировок не подменяют суточные калории;
        - исторические значения берутся только при наличии
          wellness-данных;
        - отсутствие данных не считается ошибкой API;
        - ошибки отдельных ресурсов не прерывают остальные запросы.
        """

        target = target_date or datetime.now().date()
        target_str = target.strftime("%Y-%m-%d")

        errors: dict[str, str] = {}

        # ---------------------------------------------------------
        # Авторизация
        # ---------------------------------------------------------

        if not self.api:
            try:
                if not self.login():
                    return {
                        "date": target_str,
                        "source": "garmin_connect",
                        "status": "unavailable",
                        "coverage": {},
                        "errors": {
                            "authentication":
                                "Не удалось войти в Garmin Connect."
                        },
                    }

            except RuntimeError as exc:
                return {
                    "date": target_str,
                    "source": "garmin_connect",
                    "status": "unavailable",
                    "coverage": {},
                    "errors": {
                        "authentication": str(exc)
                    },
                }

        # ---------------------------------------------------------
        # Основная суточная статистика
        # ---------------------------------------------------------

        stats = self._safe_call(
            "stats",
            lambda: self.api.get_stats(target_str),
            errors,
        )

        if not isinstance(stats, dict):
            stats = {}

        # ---------------------------------------------------------
        # Сон
        # ---------------------------------------------------------

        sleep_data = self._safe_call(
            "sleep",
            lambda: self.api.get_daily_sleep(target_str),
            errors,
        )

        if not isinstance(sleep_data, dict):
            sleep_data = {}

        # ---------------------------------------------------------
        # Дополнительная статистика пульса
        # ---------------------------------------------------------

        heart_rate_method = getattr(
            self.api,
            "get_daily_heart_rate_stats",
            None,
        )

        if callable(heart_rate_method):
            heart_rate_data = self._safe_call(
                "heart_rate",
                lambda: heart_rate_method(
                    target_str,
                    target_str,
                ),
                errors,
            )
        else:
            # Совместимость со старыми версиями garminconnect.
            heart_rate_data = self._safe_call(
                "heart_rate",
                lambda: self.api.get_heart_rates(target_str),
                errors,
            )

        # ---------------------------------------------------------
        # Дополнительная статистика стресса
        # ---------------------------------------------------------

        stress_method = getattr(
            self.api,
            "get_daily_stress_stats",
            None,
        )

        if callable(stress_method):
            stress_data = self._safe_call(
                "stress",
                lambda: stress_method(
                    target_str,
                    target_str,
                ),
                errors,
            )
        else:
            # Совместимость со старыми версиями garminconnect.
            stress_data = self._safe_call(
                "stress",
                lambda: self.api.get_stress_data(target_str),
                errors,
            )

        # ---------------------------------------------------------
        # HRV
        # ---------------------------------------------------------

        hrv_data = self._safe_call(
            "hrv",
            lambda: self.api.get_hrv_data(target_str),
            errors,
        )

        # ---------------------------------------------------------
        # Training Readiness
        # ---------------------------------------------------------

        readiness_data = self._safe_call(
            "training_readiness",
            lambda: self.api.get_training_readiness(
                target_str
            ),
            errors,
        )

        # ---------------------------------------------------------
        # Training Status
        # ---------------------------------------------------------

        training_status_data = self._safe_call(
            "training_status",
            lambda: self.api.get_training_status(
                target_str
            ),
            errors,
        )

        # ---------------------------------------------------------
        # Тренировки за последние 7 дней
        #
        # Полная историческая загрузка тренировок будет
        # выполняться отдельно в GarminSyncService.
        # ---------------------------------------------------------

        start_date = target - timedelta(days=6)
        start_str = start_date.strftime("%Y-%m-%d")

        activities_data = self._safe_call(
            "activities",
            lambda: self.api.get_activities_by_date(
                start_str,
                target_str,
            ),
            errors,
        )

        if not isinstance(activities_data, list):
            activities_data = []

        # =========================================================
        # Вспомогательные функции
        # =========================================================

        def first_not_none(*values):
            """Возвращает первое значение, отличное от None."""

            for value in values:
                if value is not None:
                    return value

            return None

        def seconds_to_minutes(seconds):
            if seconds is None:
                return None

            return round(seconds / 60, 1)

        def seconds_to_hours(seconds):
            if seconds is None:
                return None

            return round(seconds / 3600, 2)

        def has_values(data):
            """
            Проверяет, содержит ли структура реальные значения.

            Пустые словари, списки и поля со значением None
            не считаются наличием данных.
            """

            if data is None:
                return False

            if isinstance(data, dict):
                return any(
                    has_values(value)
                    for value in data.values()
                )

            if isinstance(data, (list, tuple)):
                return any(
                    has_values(value)
                    for value in data
                )

            if isinstance(data, str):
                return bool(data.strip())

            return True
        
        def extract_daily_values(data):
            """
            Нормализует ответы разных версий Garmin API.

            Поддерживает:
            - список ежедневных статистик;
            - словарь с values;
            - обычный словарь get_heart_rates/get_stress_data.
            """

            if isinstance(data, list):
                for item in data:
                    if not isinstance(item, dict):
                        continue

                    if item.get("calendarDate") != target_str:
                        continue

                    values = item.get("values")

                    if isinstance(values, dict):
                        return values

                return {}

            if isinstance(data, dict):
                if data.get("calendarDate") not in (
                    None,
                    target_str,
                ):
                    return {}

                values = data.get("values")

                if isinstance(values, dict):
                    return values

                return data

            return {}

        # ---------------------------------------------------------
        # Разделение wellness и activity данных
        # ---------------------------------------------------------

        has_wellness_data = (
            stats.get("includesWellnessData") is True
        )

        has_activity_data = (
            stats.get("includesActivityData") is True
        )

        def daily_stat(key):
            """
            Возвращает суточный показатель только при наличии
            wellness-данных.

            Это защищает от попадания калорий и расстояния
            отдельной тренировки в суточную статистику.
            """

            if not has_wellness_data:
                return None

            return stats.get(key)

        # =========================================================
        # Пульс
        # =========================================================

        heart_rate = extract_daily_values(
            heart_rate_data
        )

        heart_rate_summary = {
            "resting": first_not_none(
                heart_rate.get("restingHR"),
                heart_rate.get("restingHeartRate"),
                daily_stat("restingHeartRate"),
            ),

            "min": first_not_none(
                heart_rate.get("minHeartRate"),
                daily_stat("minHeartRate"),
            ),

            "max": first_not_none(
                heart_rate.get("maxHeartRate"),
                daily_stat("maxHeartRate"),
            ),

            "min_average": first_not_none(
                heart_rate.get("wellnessMinAvgHR"),
                daily_stat("minAvgHeartRate"),
            ),

            "max_average": first_not_none(
                heart_rate.get("wellnessMaxAvgHR"),
                daily_stat("maxAvgHeartRate"),
            ),
        }

        # =========================================================
        # Стресс
        # =========================================================

        stress = extract_daily_values(
            stress_data
        )

        stress_summary = {
            "average": first_not_none(
                stress.get("overallStressLevel"),
                stress.get("averageStressLevel"),
                stress.get("avgStressLevel"),
                daily_stat("averageStressLevel"),
            ),

            "max": first_not_none(
                stress.get("maxStressLevel"),
                daily_stat("maxStressLevel"),
            ),

            "qualifier": daily_stat(
                "stressQualifier"
            ),

            "total_minutes": seconds_to_minutes(
                daily_stat("stressDuration")
            ),

            "high_minutes": seconds_to_minutes(
                first_not_none(
                    stress.get("highStressDuration"),
                    daily_stat("highStressDuration"),
                )
            ),

            "medium_minutes": seconds_to_minutes(
                first_not_none(
                    stress.get("mediumStressDuration"),
                    daily_stat("mediumStressDuration"),
                )
            ),

            "low_minutes": seconds_to_minutes(
                first_not_none(
                    stress.get("lowStressDuration"),
                    daily_stat("lowStressDuration"),
                )
            ),

            "rest_minutes": seconds_to_minutes(
                first_not_none(
                    stress.get("restStressDuration"),
                    daily_stat("restStressDuration"),
                )
            ),

            "uncategorized_minutes": seconds_to_minutes(
                daily_stat("uncategorizedStressDuration")
            ),

            "percentage": daily_stat("stressPercentage"),

            "high_percentage": daily_stat(
                "highStressPercentage"
            ),

            "medium_percentage": daily_stat(
                "mediumStressPercentage"
            ),

            "low_percentage": daily_stat(
                "lowStressPercentage"
            ),

            "rest_percentage": daily_stat(
                "restStressPercentage"
            ),

            "uncategorized_percentage": daily_stat(
                "uncategorizedStressPercentage"
            ),
        }

        # =========================================================
        # Сон
        # =========================================================

        sleep_dto = sleep_data.get("dailySleepDTO") or {}

        if not isinstance(sleep_dto, dict):
            sleep_dto = {}

        sleep_seconds = sleep_dto.get("sleepTimeSeconds")
        deep_seconds = sleep_dto.get("deepSleepSeconds")
        light_seconds = sleep_dto.get("lightSleepSeconds")
        rem_seconds = sleep_dto.get("remSleepSeconds")
        awake_seconds = sleep_dto.get("awakeSleepSeconds")
        nap_seconds = sleep_dto.get("napTimeSeconds")

        sleep_summary = {
            "hours": seconds_to_hours(sleep_seconds),

            "deep_hours": seconds_to_hours(deep_seconds),

            "light_hours": seconds_to_hours(light_seconds),

            "rem_hours": seconds_to_hours(rem_seconds),

            "awake_hours": seconds_to_hours(awake_seconds),

            "nap_hours": seconds_to_hours(nap_seconds),

            "resting_heart_rate": first_not_none(
                sleep_data.get("restingHeartRate"),
                daily_stat("restingHeartRate"),
            ),
        }

        # =========================================================
        # Суточные калории
        # =========================================================

        # Здесь только показатели суточной статистики Garmin.
        # Калории отдельных тренировок находятся отдельно
        # в activity_totals.

        calories_summary = {
            "total": daily_stat("totalKilocalories"),

            "active": daily_stat("activeKilocalories"),

            "basal": daily_stat("bmrKilocalories"),
        }

        # =========================================================
        # Суточная активность
        # =========================================================

        daily_activity = {
            "distance_meters": first_not_none(
                daily_stat("totalDistanceMeters"),
                daily_stat("wellnessDistanceMeters"),
            ),

            "floors_ascended": daily_stat("floorsAscended"),

            "floors_descended": daily_stat("floorsDescended"),

            "active_seconds": daily_stat("activeSeconds"),

            "sedentary_seconds": daily_stat(
                "sedentarySeconds"
            ),

            "highly_active_seconds": daily_stat(
                "highlyActiveSeconds"
            ),

            "moderate_intensity_minutes": daily_stat(
                "moderateIntensityMinutes"
            ),

            "vigorous_intensity_minutes": daily_stat(
                "vigorousIntensityMinutes"
            ),

            "step_goal": daily_stat("dailyStepGoal"),
        }

        # =========================================================
        # HRV
        # =========================================================

        hrv_summary = (
            hrv_data
            if has_values(hrv_data)
            else None
        )

        # =========================================================
        # Training Readiness
        # =========================================================

        readiness_summary = None

        if isinstance(readiness_data, list):
            if readiness_data:
                readiness_summary = (
                    readiness_data[0]
                    if has_values(readiness_data[0])
                    else None
                )

        elif isinstance(readiness_data, dict):
            if has_values(readiness_data):
                readiness_summary = readiness_data

        # =========================================================
        # Training Status
        # =========================================================

        training_summary = (
            self._get_training_status_summary(
                training_status_data
            )
        )

        # =========================================================
        # Тренировки
        # =========================================================

        activities = [
            self._get_activity_summary(item)
            for item in activities_data
            if isinstance(item, dict)
        ]

        activities.sort(
            key=lambda item: item.get("date") or "",
            reverse=True,
        )

        # Только тренировки выбранной даты.
        # Остальные остаются в recent_activities.

        activities_on_date = [
            item
            for item in activities
            if (
                isinstance(item.get("date"), str)
                and item["date"].startswith(target_str)
            )
        ]

        # ---------------------------------------------------------
        # Суммарные показатели тренировок за выбранную дату
        # ---------------------------------------------------------

        def sum_activity_field(
            items: list[dict],
            field: str,
        ):
            values = [
                item.get(field)
                for item in items
                if item.get(field) is not None
            ]

            if not values:
                return None

            return sum(values)

        activity_duration = sum_activity_field(
            activities_on_date,
            "duration_seconds",
        )

        activity_calories = sum_activity_field(
            activities_on_date,
            "calories",
        )

        activity_distance = sum_activity_field(
            activities_on_date,
            "distance",
        )

        activity_totals = {
            "workout_count": len(activities_on_date),

            "duration_seconds": (
                round(activity_duration)
                if activity_duration is not None
                else None
            ),

            "calories": (
                round(activity_calories)
                if activity_calories is not None
                else None
            ),

            "distance_meters": (
                round(activity_distance)
                if activity_distance is not None
                else None
            ),
        }

        latest_activity = (
            activities_on_date[0]
            if activities_on_date
            else None
        )

        # =========================================================
        # Покрытие данных
        # =========================================================

        sleep_available = any(
            value is not None
            for value in (
                sleep_summary["hours"],
                sleep_summary["deep_hours"],
                sleep_summary["light_hours"],
                sleep_summary["rem_hours"],
                sleep_summary["awake_hours"],
                sleep_summary["nap_hours"],
            )
        )

        heart_rate_available = has_values(
            heart_rate_summary
        )

        stress_available = has_values(
            stress_summary
        )

        coverage = {
            "daily_summary": (
                "available"
                if has_wellness_data or has_activity_data
                else "no_data"
            ),

            "wellness": (
                "available"
                if has_wellness_data
                else "no_data"
            ),

            "activity": (
                "available"
                if (
                    has_activity_data
                    or bool(activities_on_date)
                )
                else "no_data"
            ),

            "sleep": (
                "available"
                if sleep_available
                else "no_data"
            ),

            "heart_rate": (
                "available"
                if heart_rate_available
                else "no_data"
            ),

            "stress": (
                "available"
                if stress_available
                else "no_data"
            ),

            "hrv": (
                "available"
                if hrv_summary is not None
                else "no_data"
            ),

            "training_status": (
                "available"
                if training_summary is not None
                else "no_data"
            ),

            "training_readiness": (
                "available"
                if readiness_summary is not None
                else "no_data"
            ),
        }

        # =========================================================
        # Итоговый ответ
        # =========================================================

        result = {
            "date": target_str,

            "source": "garmin_connect",

            # partial означает ошибку одного или нескольких
            # запросов API, а не просто отсутствие метрик.
            "status": (
                "partial"
                if errors
                else "success"
            ),

            "coverage": coverage,

            # Суточные показатели Garmin.
            "daily": {
                "steps": daily_stat("totalSteps"),

                "calories": calories_summary,

                "heart_rate": heart_rate_summary,

                "stress": stress_summary,

                "sleep": sleep_summary,

                "activity": daily_activity,
            },

            # Отдельные показатели тренировок.
            "activity_totals": activity_totals,

            # Дополнительные показатели тренировочного процесса.
            "training": training_summary,

            "hrv": hrv_summary,

            "training_readiness": readiness_summary,

            # Тренировки только за выбранную дату.
            "activities": activities_on_date,

            # Тренировки за последние 7 дней.
            "recent_activities": activities,

            "last_activity": latest_activity,

            "errors": errors,
        }

        return result
