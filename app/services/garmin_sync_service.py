# app/services/garmin_sync_service.py

import math
import logging
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.models import (
    User,
    DataSource,
    GarminConnection,
    SyncRun,
    SyncCursor,
    Workout,
    GarminActivityDetails,
    GarminActivitySet,
    utc_now,
)
from app.services.garmin_service import GarminService
from app.services.garmin_credentials import create_user_garmin_service

logger = logging.getLogger(__name__)


class GarminSyncError(Exception):
    """Ошибка синхронизации Garmin Connect."""


class GarminSyncService:
    """
    Синхронизация тренировок Garmin Connect с локальной БД.

    Первичная синхронизация:
        Загружает всю историю тренировок постранично.

    Повторная синхронизация:
        Повторно загружает тренировки за период от последней успешной
        синхронизации минус overlap_days до текущей даты.

    Все операции выполняются для существующего пользователя.
    """

    SOURCE_CODE = "garmin_connect"
    SOURCE_NAME = "Garmin Connect"
    CURSOR_TYPE = "activities"

    def __init__(
        self,
        db: Session,
        user_id: int,
        garmin_service: GarminService | None = None,
        page_size: int = 100,
        overlap_days: int = 7,
    ):
        self.db = db
        self.user_id = user_id
        self.garmin = (
            garmin_service
            if garmin_service is not None
            else create_user_garmin_service(db, user_id)
        )
        self.page_size = page_size
        self.overlap_days = overlap_days

    # ---------------------------------------------------------
    # Подготовка локальных сущностей
    # ---------------------------------------------------------

    def _get_or_create_data_source(self) -> DataSource:
        source = (
            self.db.query(DataSource)
            .filter(DataSource.code == self.SOURCE_CODE)
            .first()
        )

        if source:
            return source

        source = DataSource(
            code=self.SOURCE_CODE,
            name=self.SOURCE_NAME,
            description="Данные тренировок из Garmin Connect",
            is_active=True,
        )

        self.db.add(source)
        self.db.commit()
        self.db.refresh(source)

        return source

    def _get_user(self) -> User:
        user = (
            self.db.query(User)
            .filter(User.id == self.user_id)
            .first()
        )

        if not user:
            raise GarminSyncError(
                f"Пользователь с id={self.user_id} не найден."
            )

        return user

    def _get_or_create_connection(self) -> GarminConnection:
        connection = (
            self.db.query(GarminConnection)
            .filter(GarminConnection.user_id == self.user_id)
            .first()
        )

        if connection:
            return connection

        # Credentials привязываются к пользователю отдельно и не хранятся здесь.
        connection = GarminConnection(
            user_id=self.user_id,
            provider="garmin",
            status="disconnected",
        )

        self.db.add(connection)
        self.db.commit()
        self.db.refresh(connection)

        return connection

    def _get_cursor(
        self,
        connection_id: int,
    ) -> SyncCursor | None:
        return (
            self.db.query(SyncCursor)
            .filter(
                SyncCursor.connection_id == connection_id,
                SyncCursor.data_type == self.CURSOR_TYPE,
            )
            .first()
        )

    # ---------------------------------------------------------
    # Работа с датами и данными Garmin
    # ---------------------------------------------------------

    @staticmethod
    def _parse_datetime(value) -> datetime | None:
        """
        Преобразует дату Garmin в naive UTC datetime.

        Для startTimeGMT naive datetime считается временем UTC.
        """

        if value is None:
            return None

        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(
                value,
                tz=timezone.utc,
            ).replace(tzinfo=None)

        if isinstance(value, datetime):
            parsed = value
        else:
            value = str(value).strip()

            if not value:
                return None

            try:
                parsed = datetime.fromisoformat(
                    value.replace("Z", "+00:00")
                )
            except ValueError:
                parsed = None

                for fmt in (
                    "%Y-%m-%d %H:%M:%S",
                    "%Y-%m-%d",
                ):
                    try:
                        parsed = datetime.strptime(value, fmt)
                        break
                    except ValueError:
                        continue

                if parsed is None:
                    return None

        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)

        return parsed.astimezone(timezone.utc).replace(tzinfo=None)

    def _get_activity_start(
        self,
        activity: dict,
        user_timezone: str,
    ) -> datetime | None:
        """
        Сначала используем GMT-время Garmin.
        Если его нет — преобразуем локальное время активности
        с учётом часового пояса пользователя.
        """

        started_at = self._parse_datetime(
            activity.get("startTimeGMT")
        )

        if started_at:
            return started_at

        local_value = activity.get("startTimeLocal")

        if not local_value:
            return None

        try:
            local_dt = datetime.fromisoformat(str(local_value))
            tz = ZoneInfo(user_timezone)

            if local_dt.tzinfo is None:
                local_dt = local_dt.replace(tzinfo=tz)

            return (
                local_dt.astimezone(timezone.utc)
                .replace(tzinfo=None)
            )

        except (ValueError, TypeError, KeyError):
            return None

    @staticmethod
    def _first_not_none(data: dict, *keys):
        for key in keys:
            value = data.get(key)
            if value is not None:
                return value

        return None

    @staticmethod
    def _activity_type(activity: dict) -> str | None:
        activity_type = activity.get("activityType")

        if isinstance(activity_type, dict):
            return (
                activity_type.get("typeKey")
                or activity_type.get("typeName")
            )

        if isinstance(activity_type, str):
            return activity_type

        return None

    def _normalize_activity(
        self,
        activity: dict,
        user_timezone: str,
    ) -> dict | None:
        """
        Преобразует ответ Garmin в набор полей модели Workout.
        """

        activity_id = activity.get("activityId")

        if activity_id is None:
            return None

        started_at = self._get_activity_start(
            activity,
            user_timezone,
        )

        # Без корректной даты нельзя надёжно сохранить тренировку.
        if started_at is None:
            return None

        duration = self._first_not_none(
            activity,
            "duration",
            "durationInSeconds",
        )

        try:
            duration = float(duration) if duration is not None else None
        except (TypeError, ValueError):
            duration = None

        ended_at = (
            started_at + timedelta(seconds=duration)
            if duration is not None and duration >= 0
            else None
        )

        distance = self._first_not_none(
            activity,
            "distance",
            "distanceInMeters",
        )

        calories = self._first_not_none(
            activity,
            "calories",
            "activeKilocalories",
        )

        average_hr = self._first_not_none(
            activity,
            "averageHR",
            "avgHR",
        )

        maximum_hr = self._first_not_none(
            activity,
            "maxHR",
        )

        average_speed = self._first_not_none(
            activity,
            "averageSpeed",
            "avgSpeed",
        )

        maximum_speed = self._first_not_none(
            activity,
            "maxSpeed",
        )

        elevation_gain = self._first_not_none(
            activity,
            "elevationGain",
            "elevationGainInMeters",
        )

        elevation_loss = self._first_not_none(
            activity,
            "elevationLoss",
            "elevationLossInMeters",
        )

        values = {
            "owner_id": self.user_id,
            "external_id": str(activity_id),
            "title": (
                activity.get("activityName")
                or "Тренировка Garmin"
            ),
            "description": activity.get("description"),
            "status": "completed",
            "training_type": self._activity_type(activity),
            "started_at": started_at,
            "ended_at": ended_at,
            "duration_seconds": duration,
            "distance_meters": distance,
            "calories": calories,
            "avg_heart_rate": average_hr,
            "max_heart_rate": maximum_hr,
            "avg_speed": average_speed,
            "max_speed": maximum_speed,
            "elevation_gain_meters": elevation_gain,
            "elevation_loss_meters": elevation_loss,
        }

        # В разных версиях модели могут отличаться имена
        # некоторых дополнительных полей. Сохраняем только
        # реально существующие колонки Workout.
        column_names = set(Workout.__table__.columns.keys())

        normalized = {}

        for field, value in values.items():
            if field in column_names and value is not None:
                normalized[field] = value

        # Внешний идентификатор и владелец обязательны.
        normalized["owner_id"] = self.user_id
        normalized["external_id"] = str(activity_id)

        return normalized

    # ---------------------------------------------------------
    # Получение тренировок из Garmin
    # ---------------------------------------------------------

    def _get_all_activities(self) -> list[dict]:
        """
        Первичная загрузка всей доступной истории.

        Используется пагинация get_activities(), а не метод,
        ограниченный последними семью днями.
        """

        activities = []
        offset = 0

        while True:
            batch = self.garmin.api.get_activities(
                start=offset,
                limit=self.page_size,
            )

            if not batch:
                break

            activities.extend(batch)
            offset += len(batch)

            if len(batch) < self.page_size:
                break

        return activities

    def _get_recent_activities(
        self,
        cursor: SyncCursor,
        user_timezone: str,
    ) -> list[dict]:
        """
        Повторная синхронизация с перекрытием по датам.
        """

        last_sync = cursor.last_successful_sync_at

        if not last_sync and cursor.cursor_value:
            last_sync = self._parse_datetime(cursor.cursor_value)

        if not last_sync:
            return self._get_all_activities()

        tz = ZoneInfo(user_timezone)
        last_sync_local = last_sync.replace(
            tzinfo=timezone.utc
        ).astimezone(tz)

        start_date = (
            last_sync_local.date()
            - timedelta(days=self.overlap_days)
        )

        today = datetime.now(tz).date()

        return self.garmin.api.get_activities_by_date(
            startdate=start_date.isoformat(),
            enddate=today.isoformat(),
        )

    # ---------------------------------------------------------
    # Upsert тренировок
    # ---------------------------------------------------------

    def _save_activities(
        self,
        raw_activities: list[dict],
        source_id: int,
        user_timezone: str,
    ) -> tuple[int, int, int]:
        """
        Сохраняет тренировки.

        Возвращает:
            imported_count,
            updated_count,
            skipped_count
        """

        normalized_activities = {}

        # Убираем дубли внутри ответа Garmin.
        for raw_activity in raw_activities:
            normalized = self._normalize_activity(
                raw_activity,
                user_timezone,
            )

            if normalized is None:
                continue

            external_id = normalized["external_id"]
            normalized_activities[external_id] = normalized

        if not normalized_activities:
            return 0, 0, len(raw_activities)

        external_ids = list(normalized_activities.keys())

        existing_workouts = (
            self.db.query(Workout)
            .filter(
                Workout.owner_id == self.user_id,
                Workout.source_id == source_id,
                Workout.external_id.in_(external_ids),
            )
            .all()
        )

        existing_by_external_id = {
            workout.external_id: workout
            for workout in existing_workouts
        }

        imported_count = 0
        updated_count = 0

        for external_id, values in normalized_activities.items():
            workout = existing_by_external_id.get(external_id)

            if workout is not None:
                # Обновляем только поля, для которых Garmin
                # действительно вернул значение.
                changed = False
                for field, value in values.items():
                    if field in ("owner_id", "external_id"):
                        continue

                    if getattr(workout, field) != value:
                        setattr(workout, field, value)
                        changed = True

                if changed:
                    workout.updated_at = utc_now()
                    updated_count += 1

            else:
                workout = Workout(
                    source_id=source_id,
                    **values,
                )

                try:
                    with self.db.begin_nested():
                        self.db.add(workout)
                        self.db.flush()
                except IntegrityError:
                    workout = (
                        self.db.query(Workout)
                        .filter(
                            Workout.owner_id == self.user_id,
                            Workout.source_id == source_id,
                            Workout.external_id == external_id,
                        )
                        .first()
                    )
                    if workout is None:
                        raise

                    changed = False
                    for field, value in values.items():
                        if field in ("owner_id", "external_id"):
                            continue
                        if getattr(workout, field) != value:
                            setattr(workout, field, value)
                            changed = True
                    if changed:
                        workout.updated_at = utc_now()
                        updated_count += 1
                else:
                    imported_count += 1

        self.db.flush()

        skipped_count = (
            len(raw_activities)
            - len(normalized_activities)
        )

        return imported_count, updated_count, skipped_count

    @staticmethod
    def _parse_activity_detail_metrics(details, payload):
        """Извлекает высоту и температуру по metricDescriptors."""

        if not isinstance(payload, dict):
            return False

        descriptors = payload.get("metricDescriptors") or []
        rows = payload.get("activityDetailMetrics") or []
        indexes = {}

        for descriptor in descriptors:
            if not isinstance(descriptor, dict):
                continue
            try:
                indexes[descriptor["key"]] = int(
                    descriptor["metricsIndex"]
                )
            except (KeyError, TypeError, ValueError):
                continue

        fields = {
            "directElevation": (
                "min_elevation_meters",
                "max_elevation_meters",
                "avg_elevation_meters",
            ),
            "directAirTemperature": (
                "min_temperature_celsius",
                "max_temperature_celsius",
                "avg_temperature_celsius",
            ),
        }

        updated = False

        for key, columns in fields.items():
            index = indexes.get(key)
            if index is None:
                continue

            values = []
            for row in rows:
                if not isinstance(row, dict):
                    continue
                metrics = row.get("metrics")
                if not isinstance(metrics, list) or index >= len(metrics):
                    continue

                value = metrics[index]
                if value is None or isinstance(value, bool):
                    continue
                try:
                    number = float(value)
                except (TypeError, ValueError):
                    continue
                if math.isfinite(number):
                    values.append(number)

            if values:
                minimum, maximum, average = columns
                setattr(details, minimum, min(values))
                setattr(details, maximum, max(values))
                setattr(details, average, sum(values) / len(values))
                updated = True

        return updated

    @staticmethod
    def _parse_hr_zones(
        details,
        payload,
        total_duration_seconds=None,
    ):
        """
        Проценты рассчитываются от полной длительности активности,
        а не от суммы времени, распределённого по зонам.
        """

        if isinstance(payload, dict):
            payload = payload.get("hrTimeInZones")

        if not isinstance(payload, list):
            return False

        zones = {}

        for item in payload:
            if not isinstance(item, dict):
                continue
            try:
                zone_number = int(item.get("zoneNumber"))
                seconds = float(item.get("secsInZone"))
            except (TypeError, ValueError):
                continue

            if zone_number not in range(1, 6):
                continue
            if not math.isfinite(seconds) or seconds < 0:
                continue

            zones[zone_number] = {
                "zone_number": zone_number,
                "seconds": seconds,
                "low_boundary": item.get("zoneLowBoundary"),
            }

        # Пустой список — корректный ответ Garmin.
        if not zones:
            details.hr_zones = []
            for number in range(1, 6):
                setattr(details, f"hr_zone_{number}_seconds", None)
            return True

        try:
            denominator = float(total_duration_seconds)
        except (TypeError, ValueError):
            denominator = 0

        if not math.isfinite(denominator) or denominator <= 0:
            denominator = 0

        normalized = []

        for number in sorted(zones):
            zone = zones[number]
            seconds = zone["seconds"]
            percentage = (
                round(seconds / denominator * 100, 1)
                if denominator > 0
                else None
            )

            normalized.append({
                **zone,
                "percentage": percentage,
            })

            setattr(
                details,
                f"hr_zone_{number}_seconds",
                round(seconds),
            )

        details.hr_zones = normalized
        return True

    @staticmethod
    def _is_strength_activity(training_type):
        value = str(training_type or "").strip().lower()
        return (
            "strength" in value
            or "weight_training" in value
            or "weightlifting" in value
        )

    def _apply_activity_summary(self, details, workout, payload):
        """Сохраняет Training Effect и доступные сводные показатели."""

        if not isinstance(payload, dict):
            return

        summary = payload.get("summaryDTO")
        if not isinstance(summary, dict):
            summary = payload

        mappings = {
            "aerobic_training_effect": (
                "trainingEffect",
                "aerobicTrainingEffect",
            ),
            "anaerobic_training_effect": (
                "anaerobicTrainingEffect",
            ),
        }

        for column, keys in mappings.items():
            value = self._first_not_none(summary, *keys)
            if value is None:
                value = self._first_not_none(payload, *keys)
            if value is None:
                continue
            try:
                number = float(value)
            except (TypeError, ValueError):
                continue
            if math.isfinite(number):
                setattr(details, column, number)

        aerobic_message = summary.get("aerobicTrainingEffectMessage")
        anaerobic_message = summary.get("anaerobicTrainingEffectMessage")

        benefit = []
        if isinstance(aerobic_message, str) and aerobic_message.strip():
            benefit.append(f"Аэробный: {aerobic_message.strip()}")
        if isinstance(anaerobic_message, str) and anaerobic_message.strip():
            benefit.append(f"Анаэробный: {anaerobic_message.strip()}")
        if benefit:
            details.training_benefit = "; ".join(benefit)[:255]

        # Не перезаписываем уже имеющиеся значения отсутствующими данными.
        summary_fields = {
            "elevationGain": "elevation_gain_meters",
            "elevationLoss": "elevation_loss_meters",
        }

        workout_columns = set(Workout.__table__.columns.keys())
        for source_field, target_field in summary_fields.items():
            value = self._first_not_none(summary, source_field)
            if value is None:
                value = self._first_not_none(payload, source_field)
            if value is not None and target_field in workout_columns:
                try:
                    setattr(workout, target_field, float(value))
                except (TypeError, ValueError):
                    pass

        detail_fields = {
            "minElevation": "min_elevation_meters",
            "maxElevation": "max_elevation_meters",
            "avgElevation": "avg_elevation_meters",
            "minTemperature": "min_temperature_celsius",
            "maxTemperature": "max_temperature_celsius",
            "averageTemperature": "avg_temperature_celsius",
        }

        for source_field, target_field in detail_fields.items():
            value = summary.get(source_field)
            if value is None:
                continue
            try:
                number = float(value)
            except (TypeError, ValueError):
                continue
            if math.isfinite(number):
                setattr(details, target_field, number)

    def _save_garmin_exercise_sets(self, workout, payload):
        """Сохраняет ACTIVE и REST записи Garmin без смешивания с user sets."""

        if isinstance(payload, dict):
            records = payload.get("exerciseSets")
        else:
            records = payload

        if not isinstance(records, list):
            raise ValueError("Garmin exerciseSets имеет неверный формат")

        normalized_records = []
        seen = set()

        def optional_number(value, name, *, integer=False):
            if value is None:
                return None
            if isinstance(value, bool):
                raise ValueError(f"Garmin {name} имеет неверный формат")
            try:
                number = int(value) if integer else float(value)
            except (TypeError, ValueError, OverflowError) as exc:
                raise ValueError(
                    f"Garmin {name} имеет неверный формат"
                ) from exc
            if integer and isinstance(value, float) and not value.is_integer():
                raise ValueError(f"Garmin {name} имеет неверный формат")
            if not integer and not math.isfinite(number):
                raise ValueError(f"Garmin {name} должен быть конечным числом")
            if number < 0:
                raise ValueError(f"Garmin {name} не может быть отрицательным")
            return number

        for position, item in enumerate(records):
            if not isinstance(item, dict):
                raise ValueError("Garmin exerciseSets содержит неверную запись")

            raw_index = item.get("messageIndex")
            message_index = optional_number(
                raw_index if raw_index is not None else position,
                "messageIndex",
                integer=True,
            )
            if message_index in seen:
                raise ValueError("Garmin exerciseSets содержит повторный messageIndex")
            seen.add(message_index)

            set_type = item.get("setType", "UNKNOWN")
            if (
                not isinstance(set_type, str)
                or not set_type.strip()
                or len(set_type) > 20
            ):
                raise ValueError("Garmin setType имеет неверный формат")
            set_type = set_type.upper()

            duration = optional_number(item.get("duration"), "duration")
            repetitions = optional_number(
                item.get("repetitionCount"),
                "repetitionCount",
                integer=True,
            )
            weight = optional_number(item.get("weight"), "weight")

            raw_exercises = item.get("exercises")
            if raw_exercises is None:
                raw_exercises = []
            if not isinstance(raw_exercises, list) or any(
                not isinstance(exercise, dict)
                for exercise in raw_exercises
            ):
                raise ValueError("Garmin exercises имеет неверный формат")
            exercise = raw_exercises[0] if raw_exercises else {}

            for key, maximum_length in (
                ("name", 255),
                ("category", 100),
            ):
                value = exercise.get(key)
                if value is not None and (
                    not isinstance(value, str) or len(value) > maximum_length
                ):
                    raise ValueError(f"Garmin exercise {key} имеет неверный формат")

            weight_unit = item.get("weightUnit")
            if weight_unit is not None and (
                not isinstance(weight_unit, str) or len(weight_unit) > 20
            ):
                raise ValueError("Garmin weightUnit имеет неверный формат")

            probability = optional_number(
                exercise.get("probability"),
                "recognition probability",
            )
            if probability is not None:
                if probability > 100:
                    raise ValueError(
                        "Garmin recognition probability должна быть "
                        "долей 0–1 или процентом 0–100"
                    )
                if probability > 1:
                    probability /= 100

            raw_start_time = item.get("startTime")
            start_time = self._parse_datetime(raw_start_time)
            if raw_start_time is not None and start_time is None:
                raise ValueError("Garmin startTime имеет неверный формат")

            normalized_records.append((
                message_index,
                {
                    "set_type": set_type,
                    "start_time": start_time,
                    "duration_seconds": duration,
                    "repetition_count": repetitions,
                    "weight": weight,
                    "weight_unit": weight_unit,
                    "exercise_name": exercise.get("name"),
                    "exercise_category": exercise.get("category"),
                    "recognition_probability": probability,
                    "raw_data": item,
                },
            ))

        existing = {
            item.message_index: item
            for item in workout.garmin_sets
        }
        if not normalized_records and existing:
            raise ValueError(
                "Garmin вернул пустой exerciseSets; "
                "сохранённые подходы оставлены без изменений"
            )

        for message_index, values in normalized_records:
            record = existing.get(message_index)
            if record is None:
                record = GarminActivitySet(
                    workout_id=workout.id,
                    message_index=message_index,
                    **values,
                )
                self.db.add(record)
            else:
                for field, value in values.items():
                    setattr(record, field, value)

        # Удаляем устаревшие строки только после полного успешного ответа.
        for index, record in existing.items():
            if index not in seen:
                self.db.delete(record)

        return len(normalized_records)

    def _sync_activity_details_batch(
        self,
        source_id: int,
        raw_activities: list[dict],
        batch_size: int = 20,
    ) -> dict:
        """
        Пакетная загрузка подробностей исторических активностей.
        Успешные ресурсы повторно не запрашиваются.
        """

        result = {
            "fetched_count": 0,
            "error_count": 0,
            "errors": [],
            "processed_count": 0,
            "pending_count": 0,
            "unattempted_count": 0,
        }

        raw_by_id = {
            str(item.get("activityId")): item
            for item in raw_activities
            if isinstance(item, dict) and item.get("activityId") is not None
        }

        workouts = (
            self.db.query(Workout)
            .filter(
                Workout.owner_id == self.user_id,
                Workout.source_id == source_id,
                Workout.external_id.isnot(None),
            )
            .order_by(Workout.started_at.asc(), Workout.id.asc())
            .all()
        )

        candidates = []

        for workout in workouts:
            details = (
                self.db.query(GarminActivityDetails)
                .filter(
                    GarminActivityDetails.workout_id == workout.id
                )
                .first()
            )

            if details is None:
                details = GarminActivityDetails(workout_id=workout.id)
                self.db.add(details)
                self.db.flush()

            if not self._is_strength_activity(workout.training_type):
                if details.exercise_sets_status != "not_applicable":
                    details.exercise_sets_status = "not_applicable"

            statuses = (
                details.summary_status,
                details.activity_details_status,
                details.weather_status,
                details.hr_zones_status,
                details.exercise_sets_status,
            )

            if any(status not in ("success", "not_applicable") for status in statuses):
                candidates.append((workout, details))

        resource_names = (
            "summary",
            "activity_details",
            "weather",
            "hr_zones",
            "exercise_sets",
        )

        def candidate_priority(item):
            workout, details = item
            attempted_values = []
            has_unattempted_resource = False

            for resource in resource_names:
                status = getattr(details, f"{resource}_status")
                attempted_at = getattr(
                    details,
                    f"{resource}_attempted_at",
                )

                if status in ("success", "not_applicable"):
                    continue

                if attempted_at is None:
                    has_unattempted_resource = True
                else:
                    if attempted_at.tzinfo is not None:
                        attempted_at = attempted_at.replace(tzinfo=None)
                    attempted_values.append(attempted_at)

            oldest_attempt = (
                min(attempted_values)
                if attempted_values
                else datetime.max
            )

            started_at = workout.started_at or datetime.max
            if started_at.tzinfo is not None:
                started_at = started_at.replace(tzinfo=None)

            return (
                0 if has_unattempted_resource else 1,
                oldest_attempt,
                datetime.max - started_at,
                -workout.id,
            )

        candidates.sort(key=candidate_priority)
        batch = candidates[:max(1, int(batch_size))]

        for workout, details in batch:
            activity_id = str(workout.external_id)
            raw_activity = raw_by_id.get(activity_id)

            # 1. Summary / Training Effect.
            if details.summary_status not in ("success", "not_applicable"):
                details.summary_attempted_at = utc_now()
                try:
                    summary_payload = raw_activity

                    if summary_payload is None:
                        method = getattr(self.garmin.api, "get_activity", None)
                        if not callable(method):
                            raise RuntimeError("get_activity недоступен")
                        summary_payload = method(activity_id)

                    if not isinstance(summary_payload, dict):
                        raise ValueError("Некорректный ответ get_activity")

                    self._apply_activity_summary(
                        details,
                        workout,
                        summary_payload,
                    )
                    details.summary_status = "success"
                    details.summary_error = None
                except Exception as exc:
                    logger.exception(
                        "Garmin activity summary failed for user_id=%s activity_id=%s",
                        self.user_id,
                        activity_id,
                    )
                    details.summary_status = "failed"
                    details.summary_error = str(exc)[:2000]
                    result["error_count"] += 1
                    result["errors"].append(
                        f"{activity_id} summary: {type(exc).__name__}: {exc}"
                    )

            # 2–4. Независимые ресурсы.
            resources = (
                (
                    "activity_details",
                    "get_activity_details",
                    "raw_activity_details",
                ),
                ("weather", "get_activity_weather", "raw_weather"),
                ("hr_zones", "get_activity_hr_in_timezones", "raw_hr_zones"),
            )

            for status_name, method_name, storage_field in resources:
                status = getattr(details, f"{status_name}_status")
                if status in ("success", "not_applicable"):
                    continue

                setattr(details, f"{status_name}_attempted_at", utc_now())

                try:
                    method = getattr(self.garmin.api, method_name, None)
                    if not callable(method):
                        raise RuntimeError(f"{method_name} недоступен")

                    payload = method(activity_id)
                    if not isinstance(payload, (dict, list)):
                        raise ValueError("Некорректный ответ Garmin")

                    setattr(details, storage_field, payload)

                    if status_name == "activity_details":
                        self._parse_activity_detail_metrics(details, payload)

                    elif status_name == "hr_zones":
                        self._parse_hr_zones(
                            details,
                            payload,
                            workout.duration_seconds,
                        )

                    setattr(details, f"{status_name}_status", "success")
                    setattr(details, f"{status_name}_error", None)
                    result["fetched_count"] += 1

                except Exception as exc:
                    logger.exception(
                        "Garmin %s fetch failed for user_id=%s activity_id=%s",
                        status_name,
                        self.user_id,
                        activity_id,
                    )
                    setattr(details, f"{status_name}_status", "failed")
                    setattr(details, f"{status_name}_error", str(exc)[:2000])
                    result["error_count"] += 1
                    result["errors"].append(
                        f"{activity_id} {status_name}: "
                        f"{type(exc).__name__}: {exc}"
                    )

            # 5. Силовые подходы и периоды отдыха.
            if self._is_strength_activity(workout.training_type):
                if details.exercise_sets_status not in ("success", "not_applicable"):
                    details.exercise_sets_attempted_at = utc_now()
                    try:
                        method = getattr(
                            self.garmin.api,
                            "get_activity_exercise_sets",
                            None,
                        )
                        if not callable(method):
                            raise RuntimeError(
                                "get_activity_exercise_sets недоступен"
                            )

                        payload = method(activity_id)
                        if not isinstance(payload, (dict, list)):
                            raise ValueError(
                                "Некорректный ответ exerciseSets"
                            )

                        self._save_garmin_exercise_sets(workout, payload)
                        details.exercise_sets_status = "success"
                        details.exercise_sets_error = None
                        result["fetched_count"] += 1

                    except Exception as exc:
                        logger.exception(
                            "Garmin exercise sets fetch failed for user_id=%s activity_id=%s",
                            self.user_id,
                            activity_id,
                        )
                        details.exercise_sets_status = "failed"
                        details.exercise_sets_error = str(exc)[:2000]
                        result["error_count"] += 1
                        result["errors"].append(
                            f"{activity_id} exercise_sets: "
                            f"{type(exc).__name__}: {exc}"
                        )

            details.fetched_at = utc_now()
            result["processed_count"] += 1

            try:
                self.db.commit()
            except Exception as exc:
                self.db.rollback()
                logger.exception(
                    "Garmin activity details save failed for user_id=%s activity_id=%s",
                    self.user_id,
                    activity_id,
                )
                result["error_count"] += 1
                result["errors"].append(
                    f"{activity_id} database_save: "
                    f"{type(exc).__name__}: {exc}"
                )

        # Сколько активностей ещё ожидают завершения ресурсов.
        for workout in workouts:
            details = (
                self.db.query(GarminActivityDetails)
                .filter(
                    GarminActivityDetails.workout_id == workout.id
                )
                .first()
            )
            if details is None:
                result["pending_count"] += 1
                result["unattempted_count"] += 1
                continue

            statuses = (
                details.summary_status,
                details.activity_details_status,
                details.weather_status,
                details.hr_zones_status,
                details.exercise_sets_status,
            )
            if any(status not in ("success", "not_applicable") for status in statuses):
                result["pending_count"] += 1
                if any(
                    getattr(details, f"{resource}_status")
                    not in ("success", "not_applicable")
                    and getattr(details, f"{resource}_attempted_at") is None
                    for resource in resource_names
                ):
                    result["unattempted_count"] += 1

        result["status"] = (
            "partial"
            if result["error_count"] or result["pending_count"]
            else "success"
        )
        return result

    # ---------------------------------------------------------
    # Основной метод синхронизации
    # ---------------------------------------------------------

    def sync_activities(self) -> dict:
        """
        Выполняет первичную или повторную синхронизацию тренировок.
        """

        source = self._get_or_create_data_source()
        user = self._get_user()
        connection = self._get_or_create_connection()

        cursor = self._get_cursor(connection.id)

        initial_sync = cursor is None

        sync_run = SyncRun(
            connection_id=connection.id,
            source_id=source.id,
            started_at=utc_now(),
            status="running",
            imported_count=0,
            updated_count=0,
        )

        self.db.add(sync_run)
        self.db.commit()
        self.db.refresh(sync_run)

        try:
            # Авторизация в Garmin Connect.
            try:
                login_result = self.garmin.login()
            except Exception as login_exc:
                connection.status = "disconnected"
                connection.updated_at = utc_now()
                self.db.commit()
                raise GarminSyncError(
                    f"Ошибка авторизации Garmin Connect: {login_exc}"
                ) from login_exc

            if not login_result or self.garmin.api is None:
                connection.status = "disconnected"
                connection.updated_at = utc_now()
                self.db.commit()
                raise GarminSyncError(
                    "Не удалось авторизоваться в Garmin Connect "
                    "или Garmin API не был инициализирован."
                )

            if initial_sync:
                raw_activities = self._get_all_activities()
                sync_mode = "initial"
            else:
                raw_activities = self._get_recent_activities(
                    cursor,
                    user.timezone or "Europe/Kyiv",
                )
                sync_mode = "incremental"

            imported_count, updated_count, skipped_count = (
                self._save_activities(
                    raw_activities=raw_activities,
                    source_id=source.id,
                    user_timezone=user.timezone or "Europe/Kyiv",
                )
            )

            # Сначала сохраняем тренировки.
            self.db.commit()

            # Пакетно загружаем дополнительные ресурсы всех активностей.
            # Ошибки отдельных ресурсов не отменяют основную синхронизацию.
            details_result = self._sync_activity_details_batch(
                source_id=source.id,
                raw_activities=raw_activities,
                batch_size=20,
            )

            # Подробности можно повторно загрузить; курсор отражает
            # успешное сохранение основного списка тренировок.
            sync_finished_at = utc_now()

            if cursor is None:
                cursor = SyncCursor(
                    connection_id=connection.id,
                    data_type=self.CURSOR_TYPE,
                )
                self.db.add(cursor)

            cursor.cursor_value = sync_finished_at.isoformat()
            cursor.last_successful_sync_at = sync_finished_at
            cursor.updated_at = sync_finished_at

            connection.last_sync_at = sync_finished_at
            connection.status = "connected"
            connection.updated_at = sync_finished_at

            sync_run.finished_at = sync_finished_at
            sync_run.status = details_result["status"]
            sync_run.imported_count = imported_count
            sync_run.updated_count = updated_count
            if details_result["status"] == "partial":
                sync_run.error_message = (
                    f"Дополнительные данные ожидают обработки: "
                    f"errors={details_result['error_count']}, "
                    f"pending={details_result['pending_count']}."
                )

            self.db.commit()

            return {
                "status": details_result["status"],
                "sync_mode": sync_mode,
                "user_id": self.user_id,
                "data_source": self.SOURCE_CODE,
                "connection_id": connection.id,
                "sync_run_id": sync_run.id,
                "fetched_count": len(raw_activities),
                "imported_count": imported_count,
                "updated_count": updated_count,
                "skipped_count": skipped_count,
                "details_fetched_count": details_result["fetched_count"],
                "details_error_count": details_result["error_count"],
                "details_errors": details_result["errors"],
                "details_processed_count": details_result["processed_count"],
                "details_pending_count": details_result["pending_count"],
                "details_status": details_result["status"],
                "finished_at": sync_finished_at.isoformat(),
            }

        except Exception as exc:
            self.db.rollback()

            # SyncRun был сохранён до начала загрузки,
            # поэтому его можно обновить после rollback.
            failed_run = (
                self.db.query(SyncRun)
                .filter(SyncRun.id == sync_run.id)
                .first()
            )

            if failed_run:
                failed_run.finished_at = utc_now()
                failed_run.status = "failed"
                failed_run.error_message = str(exc)[:4000]
                self.db.commit()

            if isinstance(exc, GarminSyncError):
                raise

            raise GarminSyncError(
                f"Ошибка синхронизации тренировок: {exc}"
            ) from exc

    def sync_activities_page(
        self,
        offset: int,
        page_size: int = 10,
        details_batch_size: int = 2,
    ) -> dict:
        """Fetch and save one bounded activity page for serverless jobs."""
        source = self._get_or_create_data_source()
        user = self._get_user()
        connection = self._get_or_create_connection()
        cursor = self._get_cursor(connection.id)
        existing_ids = set(
            self.db.query(Workout.external_id)
            .filter(
                Workout.owner_id == self.user_id,
                Workout.source_id == source.id,
                Workout.external_id.isnot(None),
            )
            .all()
        )
        existing_ids = {item[0] for item in existing_ids}

        sync_run = SyncRun(
            connection_id=connection.id,
            source_id=source.id,
            started_at=utc_now(),
            status="running",
            imported_count=0,
            updated_count=0,
        )
        self.db.add(sync_run)
        self.db.commit()
        self.db.refresh(sync_run)

        try:
            login_result = self.garmin.login()
            if not login_result or self.garmin.api is None:
                raise GarminSyncError(
                    "Не удалось авторизоваться в Garmin Connect."
                )

            raw_activities = self.garmin.api.get_activities(
                start=offset,
                limit=page_size,
            )
            if not isinstance(raw_activities, list):
                raise GarminSyncError(
                    "Garmin Connect вернул некорректный список активностей."
                )

            page_ids = {
                str(item.get("activityId"))
                for item in raw_activities
                if isinstance(item, dict) and item.get("activityId") is not None
            }
            all_known = bool(page_ids) and page_ids.issubset(existing_ids)
            imported, updated, skipped = self._save_activities(
                raw_activities=raw_activities,
                source_id=source.id,
                user_timezone=user.timezone or "Europe/Kyiv",
            )
            self.db.commit()

            details = self._sync_activity_details_batch(
                source_id=source.id,
                raw_activities=raw_activities,
                batch_size=details_batch_size,
            )
            complete = (
                not raw_activities
                or len(raw_activities) < page_size
                or (cursor is not None and all_known)
            )
            finished_at = utc_now()

            if complete:
                if cursor is None:
                    cursor = SyncCursor(
                        connection_id=connection.id,
                        data_type=self.CURSOR_TYPE,
                    )
                    self.db.add(cursor)
                cursor.cursor_value = finished_at.isoformat()
                cursor.last_successful_sync_at = finished_at
                cursor.updated_at = finished_at

            connection.last_sync_at = finished_at
            connection.status = "connected"
            connection.updated_at = finished_at
            sync_run.finished_at = finished_at
            sync_run.status = details["status"]
            sync_run.imported_count = imported
            sync_run.updated_count = updated
            self.db.commit()

            return {
                "status": details["status"],
                "complete": complete,
                "next_offset": offset + len(raw_activities),
                "fetched_count": len(raw_activities),
                "imported_count": imported,
                "updated_count": updated,
                "skipped_count": skipped,
                "details_processed_count": details["processed_count"],
                "details_pending_count": details["pending_count"],
                "sync_run_id": sync_run.id,
            }
        except Exception as exc:
            self.db.rollback()
            failed_run = (
                self.db.query(SyncRun)
                .filter(SyncRun.id == sync_run.id)
                .first()
            )
            if failed_run:
                failed_run.finished_at = utc_now()
                failed_run.status = "failed"
                failed_run.error_message = str(exc)[:4000]
                self.db.commit()
            if isinstance(exc, GarminSyncError):
                raise
            raise GarminSyncError(
                f"Ошибка синхронизации страницы активностей: {exc}"
            ) from exc

    def sync_activity_details_batch(self, batch_size: int = 2) -> dict:
        """Process a bounded batch of activity detail resources."""
        source = self._get_or_create_data_source()
        login_result = self.garmin.login()
        if not login_result or self.garmin.api is None:
            raise GarminSyncError(
                "Не удалось авторизоваться в Garmin Connect."
            )
        return self._sync_activity_details_batch(
            source_id=source.id,
            raw_activities=[],
            batch_size=batch_size,
        )