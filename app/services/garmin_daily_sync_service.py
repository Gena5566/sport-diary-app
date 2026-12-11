# app/services/garmin_daily_sync_service.py

import logging
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.models import (
    User,
    DataSource,
    GarminConnection,
    SyncRun,
    SyncCursor,
    DailyHealthSummary,
    SleepSession,
    utc_now,
)
from app.services.garmin_service import GarminService
from app.services.garmin_credentials import create_user_garmin_service

logger = logging.getLogger(__name__)


class GarminDailySyncError(Exception):
    """Ошибка синхронизации суточных показателей Garmin."""


class GarminDailySyncService:
    """
    Независимая синхронизация суточных показателей Garmin.

    Типы данных:
      - daily_steps
      - daily_calories
      - daily_heart_rate
      - daily_stress
      - daily_sleep

    Дневные показатели сохраняются в DailyHealthSummary,
    сон — в SleepSession.
    Для каждого типа создаются отдельные SyncRun и SyncCursor.
    """

    SOURCE_CODE = "garmin_connect"
    SOURCE_NAME = "Garmin Connect"
    HISTORY_START = date(2023, 2, 16)

    METRIC_TYPES = (
        "daily_steps",
        "daily_calories",
        "daily_heart_rate",
        "daily_stress",
        "daily_sleep",
    )

    def __init__(
        self,
        db: Session,
        user_id: int,
        garmin_service: GarminService | None = None,
        overlap_days: int = 7,
        history_start: date | None = None,
    ):
        self.db = db
        self.user_id = user_id
        self.garmin = (
            garmin_service
            if garmin_service is not None
            else create_user_garmin_service(db, user_id)
        )
        self.overlap_days = max(0, overlap_days)
        self.history_start = history_start or self.HISTORY_START
        self._daily_cache = {}

    def _get_user(self) -> User:
        user = self.db.query(User).filter(User.id == self.user_id).first()
        if not user:
            raise GarminDailySyncError(
                f"Пользователь с id={self.user_id} не найден."
            )
        return user

    def _get_or_create_source(self) -> DataSource:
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
            description="Суточные показатели здоровья из Garmin Connect",
            is_active=True,
        )
        self.db.add(source)
        self.db.commit()
        self.db.refresh(source)
        return source

    def _get_or_create_connection(self) -> GarminConnection:
        connection = (
            self.db.query(GarminConnection)
            .filter(GarminConnection.user_id == self.user_id)
            .first()
        )
        if connection:
            return connection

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
        data_type: str,
    ) -> SyncCursor | None:
        return (
            self.db.query(SyncCursor)
            .filter(
                SyncCursor.connection_id == connection_id,
                SyncCursor.data_type == data_type,
            )
            .first()
        )

    @staticmethod
    def _as_float(value):
        if value is None:
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _as_int(value):
        if value is None:
            return None
        try:
            return int(float(value))
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _find_day_record(payload, target_date: str) -> dict:
        """
        Garmin endpoints в разных версиях возвращают dict или list.
        Ищем запись с явным подтверждением нужной календарной даты.
        """
        if isinstance(payload, list):
            for item in payload:
                found = GarminDailySyncService._find_day_record(
                    item, target_date
                )
                if found:
                    return found
            return {}

        if not isinstance(payload, dict):
            return {}

        if payload.get("calendarDate") == target_date:
            return payload

        if target_date in payload and isinstance(payload[target_date], dict):
            record = payload[target_date]
            if record.get("calendarDate") in (None, target_date):
                return record

        for key, value in payload.items():
            if key == "calendarDate":
                continue
            if isinstance(value, (dict, list)):
                found = GarminDailySyncService._find_day_record(
                    value, target_date
                )
                if found:
                    return found

        return {}

    def _cached_call(self, kind: str, day: date):
        key = (kind, day.isoformat())
        if key in self._daily_cache:
            return self._daily_cache[key]

        day_text = day.isoformat()
        try:
            if kind == "stats":
                result = self.garmin.api.get_stats(day_text)
            elif kind == "heart_rate":
                result = self.garmin.api.get_heart_rates(day_text)
            elif kind == "stress":
                result = self.garmin.api.get_all_day_stress(day_text)
            elif kind == "sleep":
                result = self.garmin.api.get_sleep_data(day_text)
            else:
                raise ValueError(f"Неизвестный тип запроса: {kind}")

            cached = (result, None)
        except Exception as exc:
            logger.exception(
                "Garmin %s request failed for user_id=%s date=%s",
                kind,
                self.user_id,
                day_text,
            )
            cached = (None, str(exc))

        self._daily_cache[key] = cached
        return cached

    @staticmethod
    def _parse_sleep_timestamp(value, user_timezone, assume_timezone="UTC"):
        if value is None:
            return None

        try:
            if isinstance(value, (int, float)):
                timestamp = float(value)
                if abs(timestamp) > 100_000_000_000:
                    timestamp /= 1000
                return datetime.fromtimestamp(
                    timestamp, tz=timezone.utc
                ).replace(tzinfo=None)

            raw = str(value).strip()
            if not raw:
                return None

            try:
                timestamp = float(raw)
                if abs(timestamp) > 100_000_000_000:
                    timestamp /= 1000
                return datetime.fromtimestamp(
                    timestamp, tz=timezone.utc
                ).replace(tzinfo=None)
            except ValueError:
                pass

            parsed = datetime.fromisoformat(
                raw.replace("Z", "+00:00")
            )

            if parsed.tzinfo is None:
                zone = (
                    timezone.utc
                    if assume_timezone == "UTC"
                    else ZoneInfo(user_timezone)
                )
                parsed = parsed.replace(tzinfo=zone)

            return parsed.astimezone(timezone.utc).replace(tzinfo=None)

        except (TypeError, ValueError, OverflowError):
            return None

    def _sleep_values_for_day(self, day: date, user_timezone: str):
        payload, error = self._cached_call("sleep", day)
        if error:
            return None, error

        if not isinstance(payload, dict):
            return {}, None

        dto = payload.get("dailySleepDTO")
        if dto is None:
            dto = payload
        if not isinstance(dto, dict):
            return {}, None

        calendar_date = dto.get("calendarDate")
        if calendar_date and str(calendar_date) != day.isoformat():
            return {}, None

        started_at = self._parse_sleep_timestamp(
            dto.get("sleepStartTimestampGMT"),
            user_timezone,
            "UTC",
        )
        if started_at is None:
            started_at = self._parse_sleep_timestamp(
                dto.get("sleepStartTimestampLocal"),
                user_timezone,
                "LOCAL",
            )

        ended_at = self._parse_sleep_timestamp(
            dto.get("sleepEndTimestampGMT"),
            user_timezone,
            "UTC",
        )
        if ended_at is None:
            ended_at = self._parse_sleep_timestamp(
                dto.get("sleepEndTimestampLocal"),
                user_timezone,
                "LOCAL",
            )

        if started_at is None or ended_at is None or ended_at <= started_at:
            return {}, None

        duration = self._as_int(dto.get("sleepTimeSeconds"))
        if duration is None:
            duration = int((ended_at - started_at).total_seconds())

        scores = dto.get("sleepScores") or {}
        overall_score = scores.get("overall") if isinstance(scores, dict) else None
        if isinstance(overall_score, dict):
            overall_score = overall_score.get("value")
        if overall_score is None:
            overall_score = dto.get("sleepScore")

        return {
            "started_at": started_at,
            "ended_at": ended_at,
            "duration_seconds": duration,
            "deep_sleep_seconds": self._as_int(
                dto.get("deepSleepSeconds")
            ),
            "light_sleep_seconds": self._as_int(
                dto.get("lightSleepSeconds")
            ),
            "rem_sleep_seconds": self._as_int(
                dto.get("remSleepSeconds")
            ),
            "awake_seconds": self._as_int(
                dto.get("awakeSleepSeconds")
            ),
            "sleep_score": self._as_float(overall_score),
        }, None

    def _values_for_metric(
        self,
        metric_type: str,
        day: date,
        user_timezone: str = "Europe/Kyiv",
    ):
        day_text = day.isoformat()

        if metric_type == "daily_sleep":
            return self._sleep_values_for_day(day, user_timezone)

        if metric_type in ("daily_steps", "daily_calories"):
            stats, error = self._cached_call("stats", day)
            if error:
                return None, error
            if not isinstance(stats, dict):
                return {}, None

            # Не принимаем калории активности за суточные калории,
            # если Garmin явно не подтвердил wellness-данные.
            if stats.get("includesWellnessData") is not True:
                return {}, None

            if metric_type == "daily_steps":
                value = self._as_int(
                    stats.get("totalSteps", stats.get("steps"))
                )
                return ({"steps": value} if value is not None else {}), None

            total = self._as_float(stats.get("totalKilocalories"))
            active = self._as_float(stats.get("activeKilocalories"))
            values = {}
            if total is not None:
                values["total_calories"] = total
            if active is not None:
                values["active_calories"] = active
            return values, None

        if metric_type == "daily_heart_rate":
            payload, error = self._cached_call("heart_rate", day)
            if error:
                # При ошибке специализированного endpoint используем stats,
                # но только если они доступны и содержат wellness.
                stats, stats_error = self._cached_call("stats", day)
                if stats_error:
                    return None, (
                        f"heart-rate endpoint: {error}; stats fallback: "
                        f"{stats_error}"
                    )
                if not isinstance(stats, dict) or (
                    stats.get("includesWellnessData") is not True
                ):
                    return None, error
                record = stats
            else:
                record = self._find_day_record(payload, day_text)
                if not record and isinstance(payload, dict):
                    record = payload
                if not record:
                    stats, stats_error = self._cached_call("stats", day)
                    if stats_error:
                        return None, stats_error
                    if (
                        isinstance(stats, dict)
                        and stats.get("includesWellnessData") is True
                    ):
                        record = stats

            values = {}
            mapping = {
                "resting_heart_rate": (
                    "restingHeartRate",
                    "restingHR",
                ),
                "average_heart_rate": (
                    "averageHeartRate",
                    "avgHeartRate",
                ),
                "minimum_heart_rate": (
                    "minHeartRate",
                    "minAvgHeartRate",
                    "wellnessMinAvgHR",
                ),
                "maximum_heart_rate": (
                    "maxHeartRate",
                    "maxAvgHeartRate",
                    "wellnessMaxAvgHR",
                ),
            }
            for column, keys in mapping.items():
                for key in keys:
                    value = self._as_float(record.get(key))
                    if value is not None:
                        values[column] = value
                        break
            # Если Garmin не предоставил готовое среднее,
            # вычисляем его по фактическим измерениям heartRateValues.
            # Индекс значения ЧСС определяем по дескрипторам Garmin.
            if "average_heart_rate" not in values:
                descriptors = record.get("heartRateValueDescriptors") or []
                heart_rate_index = None

                for descriptor in descriptors:
                    if not isinstance(descriptor, dict):
                        continue

                    if str(descriptor.get("key", "")).lower() == "heartrate":
                        try:
                            heart_rate_index = int(descriptor["index"])
                        except (KeyError, TypeError, ValueError):
                            heart_rate_index = None
                        break

                samples = record.get("heartRateValues") or []

                if heart_rate_index is not None and isinstance(samples, list):
                    heart_rates = []

                    for sample in samples:
                        if not isinstance(sample, (list, tuple)):
                            continue

                        if heart_rate_index >= len(sample):
                            continue

                        heart_rate = self._as_float(
                            sample[heart_rate_index]
                        )

                        if heart_rate is not None and heart_rate > 0:
                            heart_rates.append(heart_rate)

                    if heart_rates:
                        values["average_heart_rate"] = round(
                            sum(heart_rates) / len(heart_rates),
                            1,
                        )

            return values, None

        if metric_type == "daily_stress":
            payload, error = self._cached_call("stress", day)
            if error:
                stats, stats_error = self._cached_call("stats", day)
                if stats_error:
                    return None, (
                        f"stress endpoint: {error}; stats fallback: "
                        f"{stats_error}"
                    )
                if not isinstance(stats, dict) or (
                    stats.get("includesWellnessData") is not True
                ):
                    return None, error
                record = stats
            else:
                record = self._find_day_record(payload, day_text)
                if not record:
                    stats, stats_error = self._cached_call("stats", day)
                    if stats_error:
                        return None, stats_error
                    if (
                        isinstance(stats, dict)
                        and stats.get("includesWellnessData") is True
                    ):
                        record = stats

            value = self._as_float(
                record.get(
                    "avgStressLevel",
                    record.get(
                        "overallStressLevel",
                        record.get("averageStressLevel"),
                    ),
                )
            )
            return (
                {"average_stress_level": value}
                if value is not None else {}
            ), None

        return None, f"Неизвестный тип показателя: {metric_type}"

    def _save_sleep_session(
        self,
        source_id: int,
        day: date,
        values: dict,
    ) -> tuple[int, int]:
        if not values or not values.get("started_at") or not values.get("ended_at"):
            return 0, 0

        row = (
            self.db.query(SleepSession)
            .filter(
                SleepSession.user_id == self.user_id,
                SleepSession.source_id == source_id,
                SleepSession.sleep_date == day,
            )
            .order_by(SleepSession.started_at.desc())
            .first()
        )

        fields = (
            "started_at",
            "ended_at",
            "duration_seconds",
            "deep_sleep_seconds",
            "light_sleep_seconds",
            "rem_sleep_seconds",
            "awake_seconds",
            "sleep_score",
        )

        if row is None:
            row = SleepSession(
                user_id=self.user_id,
                source_id=source_id,
                external_id=f"garmin-sleep-{day.isoformat()}",
                sleep_date=day,
                started_at=values["started_at"],
                ended_at=values["ended_at"],
            )
            for field in fields:
                value = values.get(field)
                if value is not None:
                    setattr(row, field, value)
            try:
                with self.db.begin_nested():
                    self.db.add(row)
                    self.db.flush()
            except IntegrityError:
                row = (
                    self.db.query(SleepSession)
                    .filter(
                        SleepSession.user_id == self.user_id,
                        SleepSession.source_id == source_id,
                        SleepSession.sleep_date == day,
                    )
                    .order_by(SleepSession.started_at.desc())
                    .first()
                )
                if row is None:
                    raise
            else:
                self.db.commit()
                return 1, 0

        changed = False
        for field in fields:
            value = values.get(field)
            if value is not None and getattr(row, field) != value:
                setattr(row, field, value)
                changed = True

        if changed:
            self.db.commit()
            return 0, 1

        return 0, 0

    def _save_daily_values(
        self,
        source_id: int,
        day: date,
        values: dict,
    ) -> tuple[int, int]:
        values = {
            key: value
            for key, value in values.items()
            if value is not None
        }
        if not values:
            return 0, 0

        row = (
            self.db.query(DailyHealthSummary)
            .filter(
                DailyHealthSummary.user_id == self.user_id,
                DailyHealthSummary.source_id == source_id,
                DailyHealthSummary.metric_date == day,
            )
            .first()
        )

        imported = 0
        updated = 0

        if row is None:
            row = DailyHealthSummary(
                user_id=self.user_id,
                source_id=source_id,
                metric_date=day,
            )
            self.db.add(row)
            imported = 1

            for field, value in values.items():
                setattr(row, field, value)

            row.updated_at = utc_now()

        else:
            changed_fields = {
                field: value
                for field, value in values.items()
                if getattr(row, field) != value
            }

            if changed_fields:
                # Обновляем только поля текущего типа данных.
                # Отсутствующие значения не затирают уже сохранённые.
                for field, value in changed_fields.items():
                    setattr(row, field, value)

                row.updated_at = utc_now()
                updated = 1

        self.db.commit()
        return imported, updated

    def _date_range(
        self,
        cursor: SyncCursor | None,
        user_timezone: str,
    ) -> tuple[date, date, bool]:
        today = datetime.now(ZoneInfo(user_timezone)).date()

        if cursor is None:
            return self.history_start, today, True

        cursor_day = None
        if cursor.cursor_value:
            try:
                cursor_day = date.fromisoformat(cursor.cursor_value[:10])
            except (TypeError, ValueError):
                cursor_day = None

        if cursor_day is None and cursor.last_successful_sync_at:
            cursor_day = cursor.last_successful_sync_at.date()

        if cursor_day is None:
            return self.history_start, today, True

        return (
            max(self.history_start, cursor_day - timedelta(days=self.overlap_days)),
            today,
            False,
        )

    def _sync_one_metric(
        self,
        metric_type: str,
        source: DataSource,
        connection: GarminConnection,
        user_timezone: str,
        max_days: int | None = None,
    ) -> dict:
        cursor = self._get_cursor(connection.id, metric_type)
        start_day, end_day, initial = self._date_range(
            cursor, user_timezone
        )

        if metric_type == "daily_sleep" and cursor is None:
            today = datetime.now(ZoneInfo(user_timezone)).date()
            start_day = max(
                self.history_start,
                today - timedelta(days=30),
            )
            initial = True

        if max_days is not None:
            end_day = min(end_day, start_day + timedelta(days=max_days - 1))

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

        imported_count = 0
        updated_count = 0
        failed_dates = []

        try:
            day = start_day
            while day <= end_day:
                values, error = self._values_for_metric(
                    metric_type, day, user_timezone
                )

                if error:
                    failed_dates.append({
                        "date": day.isoformat(),
                        "error": error[:1000],
                    })
                    day += timedelta(days=1)
                    continue

                try:
                    if metric_type == "daily_sleep":
                        imported, updated = self._save_sleep_session(
                            source.id, day, values or {}
                        )
                    else:
                        imported, updated = self._save_daily_values(
                            source.id, day, values or {}
                        )
                    imported_count += imported
                    updated_count += updated
                except Exception as exc:
                    self.db.rollback()
                    logger.exception(
                        "Saving Garmin %s failed for user_id=%s date=%s",
                        metric_type,
                        self.user_id,
                        day.isoformat(),
                    )
                    failed_dates.append({
                        "date": day.isoformat(),
                        "error": str(exc)[:1000],
                    })

                day += timedelta(days=1)

            # Продвигаем курсор только до последнего непрерывно
            # обработанного дня. Дни без wellness-данных считаются
            # успешно проверенными; дни с ошибками будут повторены.
            processed_through = end_day
            if failed_dates:
                first_failed = min(
                    date.fromisoformat(item["date"])
                    for item in failed_dates
                )
                processed_through = first_failed - timedelta(days=1)

            finished_at = utc_now()

            if processed_through >= start_day:
                if cursor is None:
                    cursor = SyncCursor(
                        connection_id=connection.id,
                        data_type=metric_type,
                    )
                    self.db.add(cursor)

                cursor.cursor_value = processed_through.isoformat()
                cursor.last_successful_sync_at = finished_at
                cursor.updated_at = finished_at

            sync_run.finished_at = finished_at
            sync_run.status = "partial" if failed_dates else "success"
            sync_run.imported_count = imported_count
            sync_run.updated_count = updated_count
            if failed_dates:
                sync_run.error_message = (
                    f"Ошибки на {len(failed_dates)} датах. "
                    f"Первая: {failed_dates[0]['date']}"
                )

            connection.status = "connected"
            connection.updated_at = finished_at
            self.db.commit()

            return {
                "data_type": metric_type,
                "status": sync_run.status,
                "sync_run_id": sync_run.id,
                "sync_mode": "initial" if initial else "incremental",
                "start_date": start_day.isoformat(),
                "end_date": end_day.isoformat(),
                "processed_through": (
                    processed_through.isoformat()
                    if processed_through >= start_day else None
                ),
                "imported_count": imported_count,
                "updated_count": updated_count,
                "failed_dates": failed_dates,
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

            return {
                "data_type": metric_type,
                "status": "failed",
                "sync_run_id": sync_run.id,
                "imported_count": imported_count,
                "updated_count": updated_count,
                "error": str(exc),
            }

    def sync_daily_metric_batch(
        self,
        metric_type: str,
        max_days: int = 14,
    ) -> dict:
        """Synchronize a bounded date range for one metric type."""
        if metric_type not in self.METRIC_TYPES:
            raise ValueError(f"Unsupported Garmin metric type: {metric_type}")
        if max_days < 1:
            raise ValueError("max_days must be greater than zero.")

        user = self._get_user()
        source = self._get_or_create_source()
        connection = self._get_or_create_connection()

        try:
            login_result = self.garmin.login()
        except Exception as exc:
            connection.status = "disconnected"
            connection.updated_at = utc_now()
            self.db.commit()
            raise GarminDailySyncError(
                f"Ошибка авторизации Garmin Connect: {exc}"
            ) from exc

        if not login_result or self.garmin.api is None:
            connection.status = "disconnected"
            connection.updated_at = utc_now()
            self.db.commit()
            raise GarminDailySyncError(
                "Не удалось авторизоваться в Garmin Connect "
                "или Garmin API не был инициализирован."
            )

        self._daily_cache = {}
        result = self._sync_one_metric(
            metric_type=metric_type,
            source=source,
            connection=connection,
            user_timezone=user.timezone or "Europe/Kyiv",
            max_days=max_days,
        )
        today = datetime.now(
            ZoneInfo(user.timezone or "Europe/Kyiv")
        ).date()
        result["is_complete"] = (
            result.get("status") == "success"
            and result.get("processed_through") is not None
            and date.fromisoformat(result["processed_through"]) >= today
        )
        if result["is_complete"]:
            connection.status = "connected"
            connection.last_sync_at = utc_now()
            connection.updated_at = connection.last_sync_at
            self.db.commit()
        return result

    def sync_daily_metrics(self) -> dict:
        """
        Авторизуется один раз, затем независимо синхронизирует каждый тип.
        Ошибка одного типа не прерывает обработку остальных.
        """
        user = self._get_user()
        source = self._get_or_create_source()
        connection = self._get_or_create_connection()

        # При ошибке авторизации подключение не должно оставаться connected.
        try:
            login_result = self.garmin.login()
        except Exception as exc:
            connection.status = "disconnected"
            connection.updated_at = utc_now()
            self.db.commit()
            raise GarminDailySyncError(
                f"Ошибка авторизации Garmin Connect: {exc}"
            ) from exc

        if not login_result or self.garmin.api is None:
            connection.status = "disconnected"
            connection.updated_at = utc_now()
            self.db.commit()
            raise GarminDailySyncError(
                "Не удалось авторизоваться в Garmin Connect "
                "или Garmin API не был инициализирован."
            )

        self._daily_cache = {}
        results = []

        for metric_type in self.METRIC_TYPES:
            results.append(
                self._sync_one_metric(
                    metric_type=metric_type,
                    source=source,
                    connection=connection,
                    user_timezone=user.timezone or "Europe/Kyiv",
                )
            )

        statuses = [item["status"] for item in results]
        # Пустой список не должен ошибочно считаться успешной синхронизацией.
        if not statuses:
            overall_status = "failed"
        elif all(status == "success" for status in statuses):
            overall_status = "success"
        elif all(status == "failed" for status in statuses):
            overall_status = "failed"
        else:
            overall_status = "partial"

        sync_finished_at = utc_now()

        # Время последней синхронизации обновляется только при наличии
        # хотя бы одного успешно или частично синхронизированного результата.
        if overall_status in ("success", "partial"):
            connection.status = "connected"
            connection.last_sync_at = sync_finished_at
            connection.updated_at = sync_finished_at
            self.db.commit()

        return {
            "status": overall_status,
            "user_id": self.user_id,
            "data_source": self.SOURCE_CODE,
            "connection_id": connection.id,
            "metrics": results,
            "finished_at": sync_finished_at.isoformat(),
        }


    def sync_daily_sleep(self) -> dict:
        """Синхронизирует только сон, не затрагивая остальные метрики."""
        user = self._get_user()
        source = self._get_or_create_source()
        connection = self._get_or_create_connection()

        try:
            login_result = self.garmin.login()
        except Exception as exc:
            connection.status = "disconnected"
            connection.updated_at = utc_now()
            self.db.commit()
            raise GarminDailySyncError(
                f"Ошибка авторизации Garmin Connect: {exc}"
            ) from exc

        if not login_result or self.garmin.api is None:
            connection.status = "disconnected"
            connection.updated_at = utc_now()
            self.db.commit()
            raise GarminDailySyncError(
                "Не удалось авторизоваться в Garmin Connect "
                "или Garmin API не был инициализирован."
            )

        self._daily_cache = {}

        result = self._sync_one_metric(
            metric_type="daily_sleep",
            source=source,
            connection=connection,
            user_timezone=user.timezone or "Europe/Kyiv",
        )

        finished_at = utc_now()

        if result["status"] in ("success", "partial"):
            connection.status = "connected"
            connection.last_sync_at = finished_at
            connection.updated_at = finished_at
            self.db.commit()

        return {
            "status": result["status"],
            "user_id": self.user_id,
            "data_source": self.SOURCE_CODE,
            "connection_id": connection.id,
            "sync_type": "sleep_only",
            "sleep": result,
            "finished_at": finished_at.isoformat(),
        }
