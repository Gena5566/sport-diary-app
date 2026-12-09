import copy
import logging
import threading
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models.models import GarminConnection
from app.services.garmin_daily_sync_service import GarminDailySyncService
from app.services.garmin_sync_service import GarminSyncService

logger = logging.getLogger(__name__)

_state_lock = threading.Lock()
_sync_locks: dict[int, threading.Lock] = {}
_statuses: dict[int, dict[str, Any]] = {}
_SAFE_ERROR = "Синхронизация не выполнена. Попробуйте позже."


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
    _store_status(user_id, result)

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
            .filter(
                GarminConnection.auto_sync_enabled.is_(True),
                GarminConnection.encrypted_credentials.isnot(None),
            )
            .order_by(GarminConnection.user_id)
            .all()
        )
        due_slots = []
        current_time = now.strftime("%H:%M")
        for connection in connections:
            if not connection.encrypted_credentials.strip():
                continue
            for scheduled_time in (
                connection.auto_sync_time_1,
                connection.auto_sync_time_2,
            ):
                if scheduled_time == current_time:
                    slot = f"{now.date().isoformat()} {scheduled_time}"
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
