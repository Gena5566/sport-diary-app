import copy
import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models.models import GarminConnection, GarminSyncJob, User, utc_now
from app.services.garmin_daily_sync_service import GarminDailySyncService
from app.services.garmin_sync_service import GarminSyncService

logger = logging.getLogger(__name__)

_state_lock = threading.Lock()
_sync_locks: dict[int, threading.Lock] = {}
_statuses: dict[int, dict[str, Any]] = {}
_queued_users: set[int] = set()
_sync_executor = ThreadPoolExecutor(
    max_workers=2,
    thread_name_prefix="garmin-sync",
)
_SAFE_ERROR = "Синхронизация не выполнена. Попробуйте позже."
_JOB_ERROR = (
    "Синхронизация не выполнена. Проверьте подключение Garmin "
    "и попробуйте ещё раз."
)
_ACTIVITY_PAGE_SIZE = 10
_DETAILS_BATCH_SIZE = 2
_METRIC_BATCH_DAYS = 14


class GarminSyncAlreadyRunning(Exception):
    """Синхронизация Garmin уже выполняется для этого пользователя."""


def _lock_for_user(user_id: int) -> threading.Lock:
    with _state_lock:
        lock = _sync_locks.get(user_id)
        if lock is None:
            lock = threading.Lock()
            _sync_locks[user_id] = lock
        return lock


def _new_status(user_id: int) -> dict[str, Any]:
    return {
        "status": "idle",
        "started_at": None,
        "finished_at": None,
        "user_id": user_id,
        "activities": None,
        "daily_metrics": None,
        "errors": [],
    }


def get_sync_status(user_id: int) -> dict:
    """Возвращает только состояние синхронизации указанного пользователя."""
    with _state_lock:
        return copy.deepcopy(_statuses.get(user_id, _new_status(user_id)))


def _job_status(job: GarminSyncJob) -> dict:
    return {
        "job_id": job.id,
        "status": job.status,
        "stage": job.stage,
        "activity_offset": job.activity_offset,
        "metric_index": job.metric_index,
        "started_at": job.created_at.isoformat() if job.created_at else None,
        "finished_at": job.finished_at.isoformat() if job.finished_at else None,
        "error": job.error_message,
    }


def get_garmin_sync_job_status(db: Session, user_id: int) -> dict:
    job = (
        db.query(GarminSyncJob)
        .filter(GarminSyncJob.user_id == user_id)
        .order_by(GarminSyncJob.id.desc())
        .first()
    )
    return _job_status(job) if job else _new_status(user_id)


def create_garmin_sync_job(db: Session, user_id: int) -> dict:
    active = (
        db.query(GarminSyncJob)
        .filter(
            GarminSyncJob.user_id == user_id,
            GarminSyncJob.status.in_(("queued", "running")),
        )
        .order_by(GarminSyncJob.id.desc())
        .first()
    )
    if active:
        return _job_status(active)

    now = utc_now()
    job = GarminSyncJob(
        user_id=user_id,
        status="queued",
        stage="activities",
        created_at=now,
        updated_at=now,
    )
    db.add(job)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        active = (
            db.query(GarminSyncJob)
            .filter(
                GarminSyncJob.user_id == user_id,
                GarminSyncJob.status.in_(("queued", "running")),
            )
            .order_by(GarminSyncJob.id.desc())
            .first()
        )
        if active is None:
            raise
        return _job_status(active)
    db.refresh(job)
    return _job_status(job)


def process_garmin_sync_job(db: Session, user_id: int) -> dict:
    now = utc_now()
    job = (
        db.query(GarminSyncJob)
        .filter(
            GarminSyncJob.user_id == user_id,
            GarminSyncJob.status.in_(("queued", "running")),
        )
        .order_by(GarminSyncJob.id.desc())
        .first()
    )
    if job is None:
        return get_garmin_sync_job_status(db, user_id)

    claimed = (
        db.query(GarminSyncJob)
        .filter(
            GarminSyncJob.id == job.id,
            GarminSyncJob.user_id == user_id,
            GarminSyncJob.status.in_(("queued", "running")),
            (GarminSyncJob.lock_until.is_(None))
            | (GarminSyncJob.lock_until <= now),
        )
        .update(
            {
                GarminSyncJob.status: "running",
                GarminSyncJob.lock_until: now + timedelta(minutes=4),
                GarminSyncJob.updated_at: now,
            },
            synchronize_session=False,
        )
    )
    db.commit()
    if not claimed:
        db.refresh(job)
        return _job_status(job)

    db.refresh(job)
    try:
        if job.stage == "activities":
            result = GarminSyncService(
                db=db,
                user_id=user_id,
            ).sync_activities_page(
                offset=job.activity_offset,
                page_size=_ACTIVITY_PAGE_SIZE,
                details_batch_size=_DETAILS_BATCH_SIZE,
            )
            job.activity_offset = result["next_offset"]
            if result["complete"]:
                job.stage = "details"

        elif job.stage == "details":
            result = GarminSyncService(
                db=db,
                user_id=user_id,
            ).sync_activity_details_batch(
                batch_size=_DETAILS_BATCH_SIZE,
            )
            if result["error_count"]:
                job.had_errors = True
            if result["unattempted_count"] == 0:
                job.stage = "metrics"

        elif job.stage == "metrics":
            metric_types = GarminDailySyncService.METRIC_TYPES
            if job.metric_index >= len(metric_types):
                job.status = "partial" if job.had_errors else "success"
                job.finished_at = utc_now()
            else:
                metric_type = metric_types[job.metric_index]
                result = GarminDailySyncService(
                    db=db,
                    user_id=user_id,
                ).sync_daily_metric_batch(
                    metric_type=metric_type,
                    max_days=_METRIC_BATCH_DAYS,
                )
                if result["status"] in ("failed", "partial"):
                    job.had_errors = True
                if result.get("is_complete") or result["status"] in (
                    "failed",
                    "partial",
                ):
                    job.metric_index += 1
                if job.metric_index >= len(metric_types):
                    job.status = "partial" if job.had_errors else "success"
                    job.finished_at = utc_now()
        else:
            raise RuntimeError("Unknown Garmin sync job stage.")

        job.lock_until = None
        job.updated_at = utc_now()
        db.commit()
        db.refresh(job)
        return _job_status(job)
    except Exception:
        db.rollback()
        logger.exception(
            "Garmin sync job step failed for user_id=%s job_id=%s",
            user_id,
            job.id,
        )
        failed_job = (
            db.query(GarminSyncJob)
            .filter(GarminSyncJob.id == job.id)
            .first()
        )
        if failed_job:
            failed_job.status = "failed"
            failed_job.error_message = _JOB_ERROR
            failed_job.finished_at = utc_now()
            failed_job.lock_until = None
            failed_job.updated_at = utc_now()
            db.commit()
            return _job_status(failed_job)
        raise


def _sanitize_errors(value):
    if isinstance(value, dict):
        return {
            key: (
                _SAFE_ERROR
                if key.lower() in {"error", "error_message", "message"}
                else _sanitize_errors(item)
                if key.lower() == "errors" or key.lower().endswith("_errors")
                else item
            )
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [
            _sanitize_errors(item) if isinstance(item, (dict, list))
            else _SAFE_ERROR
            for item in value
        ]
    return _SAFE_ERROR


def _sanitize_result(result: dict) -> dict:
    return {
        key: (
            _sanitize_errors(value)
            if key.lower() in {"errors", "error", "error_message"}
            or key.lower().endswith("_errors")
            else (
                [_sanitize_result(item) if isinstance(item, dict) else item
                 for item in value]
                if isinstance(value, list)
                else _sanitize_result(value)
                if isinstance(value, dict)
                else value
            )
        )
        for key, value in result.items()
    }


def _store_status(user_id: int, result: dict) -> None:
    with _state_lock:
        _statuses[user_id] = copy.deepcopy(_sanitize_result(result))


def _run_submitted_garmin_sync(user_id: int) -> None:
    try:
        run_garmin_sync_with_session(user_id)
    except GarminSyncAlreadyRunning:
        logger.info(
            "Submitted Garmin sync skipped because another sync is running: "
            "user_id=%s",
            user_id,
        )
        with _state_lock:
            current = _statuses.get(user_id)
            if current is None or current.get("status") == "queued":
                failed = _new_status(user_id)
                failed.update({
                    "status": "failed",
                    "finished_at": datetime.now(timezone.utc).isoformat(),
                    "errors": [{
                        "component": "orchestrator",
                        "message": _SAFE_ERROR,
                    }],
                })
                _statuses[user_id] = failed
    except Exception:
        logger.exception(
            "Submitted Garmin sync failed unexpectedly: user_id=%s",
            user_id,
        )
        result = _new_status(user_id)
        result.update({
            "status": "failed",
            "finished_at": datetime.now(timezone.utc).isoformat(),
            "errors": [{
                "component": "orchestrator",
                "message": _SAFE_ERROR,
            }],
        })
        _store_status(user_id, result)
    finally:
        with _state_lock:
            _queued_users.discard(user_id)


def submit_garmin_sync(user_id: int) -> dict:
    """Queue a full sync in a process-owned worker and return immediately."""
    with _state_lock:
        current = _statuses.get(user_id)
        if (
            user_id in _queued_users
            or (current is not None and current.get("status") == "running")
        ):
            raise GarminSyncAlreadyRunning(
                "Синхронизация Garmin уже выполняется."
            )

        _queued_users.add(user_id)
        queued = _new_status(user_id)
        queued.update({
            "status": "queued",
            "started_at": datetime.now(timezone.utc).isoformat(),
        })
        _statuses[user_id] = queued

    try:
        _sync_executor.submit(_run_submitted_garmin_sync, user_id)
    except Exception:
        with _state_lock:
            _queued_users.discard(user_id)
        raise

    return get_sync_status(user_id)


def run_garmin_sync(db: Session, user_id: int) -> dict:
    """
    Последовательно синхронизирует тренировки и суточные показатели
    только для указанного пользователя.
    """
    sync_lock = _lock_for_user(user_id)
    if not sync_lock.acquire(blocking=False):
        raise GarminSyncAlreadyRunning(
            "Синхронизация Garmin уже выполняется."
        )

    result = _new_status(user_id)
    result.update({
        "status": "running",
        "started_at": datetime.now(timezone.utc).isoformat(),
    })
    with _state_lock:
        _queued_users.discard(user_id)
        _statuses[user_id] = copy.deepcopy(result)

    try:
        for component, service_factory, method in (
            (
                "activities",
                lambda: GarminSyncService(db=db, user_id=user_id),
                "sync_activities",
            ),
            (
                "daily_metrics",
                lambda: GarminDailySyncService(db=db, user_id=user_id),
                "sync_daily_metrics",
            ),
        ):
            try:
                service = service_factory()
                result[component] = getattr(service, method)()
            except Exception:
                db.rollback()
                logger.exception(
                    "Garmin %s synchronization failed for user_id=%s",
                    component,
                    user_id,
                )
                result["errors"].append({
                    "component": component,
                    "message": _SAFE_ERROR,
                })

        statuses = [
            (result["activities"] or {}).get("status"),
            (result["daily_metrics"] or {}).get("status"),
        ]
        if all(status == "success" for status in statuses):
            result["status"] = "success"
        elif any(status in ("success", "partial") for status in statuses):
            result["status"] = "partial"
        else:
            result["status"] = "failed"

    except Exception:
        logger.exception(
            "Unexpected Garmin orchestrator error for user_id=%s",
            user_id,
        )
        result["errors"].append({
            "component": "orchestrator",
            "message": _SAFE_ERROR,
        })
        result["status"] = "failed"
        db.rollback()

    finally:
        result["finished_at"] = datetime.now(timezone.utc).isoformat()
        result = _sanitize_result(result)
        _store_status(user_id, result)
        sync_lock.release()

    return result


def run_garmin_sync_with_session(user_id: int) -> dict:
    """Создаёт отдельную SQLAlchemy-сессию для одного пользователя."""
    db = SessionLocal()
    try:
        return run_garmin_sync(db=db, user_id=user_id)
    finally:
        db.close()


def run_due_configured_users_garmin_sync(now: datetime) -> list[dict]:
    """Запускает для каждого пользователя только наступившие автослоты."""
    if now.tzinfo is None:
        raise ValueError("Scheduled Garmin sync time must be timezone-aware.")

    db = SessionLocal()
    try:
        connections = (
            db.query(GarminConnection)
            .join(User, User.id == GarminConnection.user_id)
            .filter(
                GarminConnection.auto_sync_enabled.is_(True),
                GarminConnection.encrypted_credentials.isnot(None),
            )
            .order_by(GarminConnection.user_id)
            .all()
        )
        due_slots = []
        for connection in connections:
            if not connection.encrypted_credentials.strip():
                continue
            user_timezone = ZoneInfo(connection.user.timezone or "Europe/Kyiv")
            local_now = now.astimezone(user_timezone)
            current_time = local_now.strftime("%H:%M")
            for scheduled_time in (
                connection.auto_sync_time_1,
                connection.auto_sync_time_2,
            ):
                if scheduled_time == current_time:
                    slot = f"{local_now.date().isoformat()} {scheduled_time}"
                    if connection.last_auto_sync_slot != slot:
                        due_slots.append((connection, slot))

        for connection, slot in due_slots:
            connection.last_auto_sync_slot = slot
        if due_slots:
            db.commit()
        user_ids = [connection.user_id for connection, _ in due_slots]
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

    results = []
    for user_id in user_ids:
        try:
            results.append(run_garmin_sync_with_session(user_id))
        except GarminSyncAlreadyRunning:
            logger.info(
                "Scheduled Garmin sync skipped for busy user_id=%s",
                user_id,
            )
    return results


def run_garmin_sleep_sync(db: Session, user_id: int) -> dict:
    """Запускает синхронизацию сна под блокировкой пользователя."""
    sync_lock = _lock_for_user(user_id)
    if not sync_lock.acquire(blocking=False):
        raise GarminSyncAlreadyRunning(
            "Синхронизация Garmin уже выполняется."
        )

    result = _new_status(user_id)
    result.update({
        "status": "running",
        "started_at": datetime.now(timezone.utc).isoformat(),
    })
    _store_status(user_id, result)

    try:
        sleep_result = GarminDailySyncService(
            db=db,
            user_id=user_id,
        ).sync_daily_sleep()
        result["daily_metrics"] = sleep_result
        result["status"] = sleep_result.get("status", "failed")
        return _sanitize_result(sleep_result)
    except Exception:
        db.rollback()
        logger.exception(
            "Garmin sleep synchronization failed for user_id=%s",
            user_id,
        )
        result["status"] = "failed"
        result["errors"] = [{
            "component": "sleep",
            "message": _SAFE_ERROR,
        }]
        raise
    finally:
        result["finished_at"] = datetime.now(timezone.utc).isoformat()
        _store_status(user_id, result)
        sync_lock.release()


def run_garmin_sleep_sync_with_session(user_id: int) -> dict:
    """Создаёт отдельную SQLAlchemy-сессию для синхронизации сна."""
    db = SessionLocal()
    try:
        return run_garmin_sleep_sync(db=db, user_id=user_id)
    finally:
        db.close()
