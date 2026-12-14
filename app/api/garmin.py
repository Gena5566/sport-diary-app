
"""API для работы с Garmin Connect."""

import asyncio
import logging
import os
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.models.models import (
    DataSource,
    GarminConnection,
    User,
    Workout,
    WorkoutSegment,
    WorkoutExerciseGroup,
    WorkoutExercise,
)
from app.api.auth import (
    get_current_user,
    verify_csrf_token,
    verify_secure_transport,
)

from app.services.garmin_metrics_service import garmin_metrics_service
from app.services.garmin_credentials import (
    GarminCredentialsError,
    delete_user_garmin_tokens,
    encrypt_garmin_credentials,
)
from app.services.garmin_orchestrator import (
    GarminSyncAlreadyRunning,
    create_garmin_sync_job,
    get_sync_status,
    get_garmin_sync_job_status,
    process_garmin_sync_job,
    run_garmin_sleep_sync_with_session,
    submit_garmin_sync,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/garmin",
    tags=["garmin"],
)


class GarminCredentialsRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=1024)


class GarminAutoSyncRequest(BaseModel):
    enabled: bool
    time_1: str = Field(pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    time_2: str = Field(pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")


@router.get("/metrics")
def get_garmin_metrics(
    target_date: date | None = Query(
        default=None,
        description="Дата показателей в формате YYYY-MM-DD",
    ),
    current_user: User = Depends(get_current_user),
):
    """
    Возвращает сохранённые в SQLite показатели Garmin.

    Endpoint не выполняет запросов к Garmin Connect.
    Данные читаются из существующих ORM-таблиц.
    """

    try:
        return garmin_metrics_service.get_user_metrics(
            user_id=current_user.id,
            target_date=target_date,
        )

    except Exception as exc:
        logger.exception(
            "Ошибка получения метрик Garmin: user_id=%s, date=%s",
            current_user.id,
            target_date,
        )

        raise HTTPException(
            status_code=500,
            detail="Не удалось получить показатели Garmin из базы данных.",
        ) from exc


@router.get("/activity/latest")
def get_latest_garmin_activity(
    workout_id: int | None = Query(default=None, ge=1),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Возвращает последнюю активность Garmin или конкретную тренировку.

    Только чтение локальной базы данных.
    Запросов к Garmin Connect нет.
    """

    query = (
        db.query(Workout)
        .options(
            selectinload(Workout.garmin_details),
            selectinload(Workout.garmin_sets),
            selectinload(Workout.segments)
            .selectinload(WorkoutSegment.groups)
            .selectinload(WorkoutExerciseGroup.exercises)
            .selectinload(WorkoutExercise.sets),
            selectinload(Workout.segments)
            .selectinload(WorkoutSegment.exercises)
            .selectinload(WorkoutExercise.sets),
        )
        .filter(Workout.owner_id == current_user.id)
    )

    if workout_id is not None:
        activity = query.filter(
            Workout.id == workout_id
        ).first()
    else:
        source = (
            db.query(DataSource)
            .filter(DataSource.code == "garmin_connect")
            .first()
        )

        if source is None:
            return {"status": "empty", "activity": None}

        activity = (
            query
            .filter(
                Workout.source_id == source.id,
                Workout.started_at.isnot(None),
            )
            .order_by(
                Workout.started_at.desc(),
                Workout.id.desc(),
            )
            .first()
        )

    if activity is None:
        return {"status": "empty", "activity": None}

    def iso(value):
        return value.isoformat() if value is not None else None

    def enum_value(value):
        return value.value if hasattr(value, "value") else value

    details = activity.garmin_details

    garmin_details = None

    if details is not None:
        garmin_details = {
            "aerobic_training_effect": details.aerobic_training_effect,
            "anaerobic_training_effect": details.anaerobic_training_effect,
            "training_benefit": details.training_benefit,

            "min_elevation_meters": details.min_elevation_meters,
            "max_elevation_meters": details.max_elevation_meters,
            "avg_elevation_meters": details.avg_elevation_meters,

            "min_temperature_celsius": details.min_temperature_celsius,
            "max_temperature_celsius": details.max_temperature_celsius,
            "avg_temperature_celsius": details.avg_temperature_celsius,

            "hr_zone_1_seconds": details.hr_zone_1_seconds,
            "hr_zone_2_seconds": details.hr_zone_2_seconds,
            "hr_zone_3_seconds": details.hr_zone_3_seconds,
            "hr_zone_4_seconds": details.hr_zone_4_seconds,
            "hr_zone_5_seconds": details.hr_zone_5_seconds,

            "hr_zones": details.hr_zones,
            "fetched_at": iso(details.fetched_at),

            "resource_status": {
                "summary": {
                    "status": details.summary_status,
                    "attempted_at": iso(details.summary_attempted_at),
                    "error": details.summary_error,
                },
                "activity_details": {
                    "status": details.activity_details_status,
                    "attempted_at": iso(details.activity_details_attempted_at),
                    "error": details.activity_details_error,
                },
                "weather": {
                    "status": details.weather_status,
                    "attempted_at": iso(details.weather_attempted_at),
                    "error": details.weather_error,
                },
                "hr_zones": {
                    "status": details.hr_zones_status,
                    "attempted_at": iso(details.hr_zones_attempted_at),
                    "error": details.hr_zones_error,
                },
                "exercise_sets": {
                    "status": details.exercise_sets_status,
                    "attempted_at": iso(details.exercise_sets_attempted_at),
                    "error": details.exercise_sets_error,
                },
            },
        }

    garmin_sets = [
        {
            "id": item.id,
            "message_index": item.message_index,
            "set_type": item.set_type,
            "start_time": iso(item.start_time),
            "duration_seconds": item.duration_seconds,
            "repetition_count": item.repetition_count,
            "weight": item.weight,
            "weight_unit": item.weight_unit,
            "exercise_name": item.exercise_name,
            "exercise_category": item.exercise_category,
            "recognition_probability": item.recognition_probability,
        }
        for item in activity.garmin_sets
    ]

    segments = []
    all_exercises = []
    all_sets = []

    for segment in sorted(
        activity.segments,
        key=lambda item: item.order_index or 0,
    ):
        segment_exercises = []

        for exercise in sorted(
            segment.exercises,
            key=lambda item: item.order_index or 0,
        ):
            sets = []

            for exercise_set in sorted(
                exercise.sets,
                key=lambda item: item.set_number or 0,
            ):
                set_data = {
                    "id": exercise_set.id,
                    "set_number": exercise_set.set_number,
                    "round_number": exercise_set.round_number,
                    "circuit_number": exercise_set.circuit_number,
                    "repetitions": exercise_set.repetitions,
                    "weight_kg": (
                        float(exercise_set.weight_kg)
                        if exercise_set.weight_kg is not None
                        else None
                    ),
                    "duration_seconds": exercise_set.duration_seconds,
                    "distance_meters": exercise_set.distance_meters,
                    "rest_seconds": exercise_set.rest_seconds,
                    "perceived_exertion": exercise_set.perceived_exertion,
                    "notes": exercise_set.notes,
                }

                sets.append(set_data)
                all_sets.append(set_data)

            exercise_data = {
                "id": exercise.id,
                "exercise_name": exercise.exercise_name,
                "order_index": exercise.order_index,
                "notes": exercise.notes,
                "sets": sets,
            }

            segment_exercises.append(exercise_data)
            all_exercises.append(exercise_data)

        groups = []

        for group in sorted(
            segment.groups,
            key=lambda item: item.order_index or 0,
        ):
            groups.append({
                "id": group.id,
                "group_type": enum_value(group.group_type),
                "name": group.name,
                "rounds_count": group.rounds_count,
                "rest_seconds": group.rest_seconds,
            })

        segments.append({
            "id": segment.id,
            "name": segment.name,
            "segment_type": enum_value(segment.segment_type),
            "order_index": segment.order_index,
            "duration_seconds": segment.duration_seconds,
            "rest_seconds": segment.rest_seconds,
            "repetition_type": enum_value(segment.repetition_type),
            "planned_count": segment.planned_count,
            "item_duration_seconds": segment.item_duration_seconds,
            "activity_mode": segment.activity_mode,
            "groups": groups,
            "exercises": segment_exercises,
        })

    total_reps = sum(
        item["repetitions"] or 0
        for item in all_sets
    )

    work_durations = [
        item["duration_seconds"]
        for item in all_sets
        if item["duration_seconds"] is not None
    ]

    rest_durations = [
        item["rest_seconds"]
        for item in all_sets
        if item["rest_seconds"] is not None
    ]

    work_time = (
        sum(work_durations)
        if work_durations
        else None
    )

    average_set_duration = (
        work_time / len(work_durations)
        if work_durations
        else None
    )

    # Если Garmin успешно ответил, используем его наборы как источник истины.
    # Успешный пустой список также считается окончательным результатом.
    use_garmin_sets = (
        details is not None
        and details.exercise_sets_status == "success"
    )

    if use_garmin_sets:
        active_sets = [
            item for item in garmin_sets
            if (item["set_type"] or "").upper() == "ACTIVE"
        ]
        rest_sets = [
            item for item in garmin_sets
            if (item["set_type"] or "").upper() == "REST"
        ]

        garmin_work_durations = [
            item["duration_seconds"]
            for item in active_sets
            if item["duration_seconds"] is not None
        ]
        garmin_rest_durations = [
            item["duration_seconds"]
            for item in rest_sets
            if item["duration_seconds"] is not None
        ]

        garmin_work_time = (
            sum(garmin_work_durations)
            if garmin_work_durations else None
        )
        garmin_rest_time = (
            sum(garmin_rest_durations)
            if garmin_rest_durations else None
        )

        strength_summary = {
            "source": "garmin",
            "total_exercises": len({
                item["exercise_name"]
                for item in active_sets
                if item["exercise_name"]
            }),
            "total_sets": len(active_sets),
            "total_rest_periods": len(rest_sets),
            "total_records": len(garmin_sets),
            "total_repetitions": sum(
                item["repetition_count"] or 0
                for item in active_sets
            ),
            "work_time_seconds": garmin_work_time,
            "rest_time_seconds": garmin_rest_time,
            "average_set_duration_seconds": (
                garmin_work_time / len(garmin_work_durations)
                if garmin_work_durations else None
            ),
        }
    else:
        strength_summary = {
            "source": "local",
            "total_exercises": len(all_exercises),
            "total_sets": len(all_sets),
            "total_rest_periods": len(rest_durations),
            "total_records": len(all_sets),
            "total_repetitions": total_reps,
            "work_time_seconds": work_time,
            "rest_time_seconds": (
                sum(rest_durations) if rest_durations else None
            ),
            "average_set_duration_seconds": average_set_duration,
        }

    return {
        "status": "success",
        "activity": {
            "id": activity.id,
            "activity_id": activity.external_id,
            "title": activity.title,
            "description": activity.description,
            "training_type": activity.training_type,
            "status": activity.status,

            "started_at": iso(activity.started_at),
            "ended_at": iso(activity.ended_at),
            "duration_seconds": activity.duration_seconds,

            "distance_meters": activity.distance_meters,
            "calories": activity.calories,

            "avg_heart_rate": activity.avg_heart_rate,
            "max_heart_rate": activity.max_heart_rate,

            "avg_speed": activity.avg_speed,
            "max_speed": activity.max_speed,
            "avg_pace_seconds_per_km": activity.avg_pace_seconds_per_km,

            "elevation_gain_meters": activity.elevation_gain_meters,
            "elevation_loss_meters": activity.elevation_loss_meters,

            "intensity": activity.intensity,
            "perceived_exertion": activity.perceived_exertion,
            "notes": activity.notes,

            "created_at": iso(activity.created_at),
            "updated_at": iso(activity.updated_at),

            "garmin_details": garmin_details,

            "garmin_sets": garmin_sets,
            "segments": segments,
            "strength_summary": strength_summary,
        },
    }


@router.post("/sync", status_code=202)
def manual_garmin_sync(
    current_user: User = Depends(get_current_user),
    _: None = Depends(verify_csrf_token),
    db: Session = Depends(get_db),
):
    """Starts a Garmin sync without waiting for the full history import."""
    connection = (
        db.query(GarminConnection)
        .filter(GarminConnection.user_id == current_user.id)
        .first()
    )
    if connection is None or not (
        connection.encrypted_credentials
        and connection.encrypted_credentials.strip()
    ):
        raise HTTPException(
            status_code=409,
            detail="Сначала сохраните данные Garmin Connect в настройках профиля.",
        )

    try:
        if os.getenv("VERCEL") == "1":
            result = create_garmin_sync_job(
                db,
                int(current_user.id),
            )
            result["execution_mode"] = "browser_batches"
            return result

        return submit_garmin_sync(int(current_user.id))

    except GarminSyncAlreadyRunning as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception(
            "Ошибка ручной Garmin-синхронизации: user_id=%s",
            current_user.id,
        )

        raise HTTPException(
            status_code=500,
            detail="Не удалось выполнить синхронизацию Garmin.",
        ) from exc


@router.post("/sync/step")
def process_garmin_sync_step(
    current_user: User = Depends(get_current_user),
    _: None = Depends(verify_csrf_token),
    db: Session = Depends(get_db),
):
    """Processes one bounded Garmin sync batch on Vercel."""
    if os.getenv("VERCEL") != "1":
        raise HTTPException(
            status_code=409,
            detail="Пакетная обработка используется только в Vercel.",
        )
    return process_garmin_sync_job(db, int(current_user.id))


@router.post("/sync/sleep")
async def manual_garmin_sleep_sync(
    current_user: User = Depends(get_current_user),
    _: None = Depends(verify_csrf_token),
):
    """Ручная синхронизация только данных сна."""

    try:
        return await asyncio.to_thread(
            run_garmin_sleep_sync_with_session,
            current_user.id,
        )

    except GarminSyncAlreadyRunning as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception(
            "Ошибка синхронизации сна Garmin: user_id=%s",
            current_user.id,
        )
        raise HTTPException(
            status_code=500,
            detail="Не удалось синхронизировать данные сна Garmin.",
        ) from exc


@router.get("/sync/status")
def get_garmin_sync_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Возвращает состояние синхронизации текущего пользователя."""

    if os.getenv("VERCEL") == "1":
        return get_garmin_sync_job_status(db, int(current_user.id))
    return get_sync_status(int(current_user.id))


@router.post("/credentials")
def save_garmin_credentials(
    credentials: GarminCredentialsRequest,
    current_user: User = Depends(get_current_user),
    _: None = Depends(verify_csrf_token),
    __: None = Depends(verify_secure_transport),
    db: Session = Depends(get_db),
):
    """Сохраняет зашифрованные учётные данные Garmin текущего пользователя."""
    try:
        encrypted_credentials = encrypt_garmin_credentials(
            str(credentials.email),
            credentials.password,
        )
    except GarminCredentialsError as exc:
        raise HTTPException(
            status_code=503,
            detail="Защищённое хранилище Garmin временно недоступно.",
        ) from exc

    try:
        delete_user_garmin_tokens(current_user.id)
    except GarminCredentialsError as exc:
        logger.error(
            "Garmin token cleanup failed during credential update for user_id=%s (%s)",
            current_user.id,
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=503,
            detail="Не удалось безопасно обновить данные Garmin.",
        ) from None

    connection = (
        db.query(GarminConnection)
        .filter(GarminConnection.user_id == current_user.id)
        .first()
    )
    if connection is None:
        connection = GarminConnection(
            user_id=current_user.id,
            provider="garmin",
            status="disconnected",
        )
        db.add(connection)

    connection.encrypted_credentials = encrypted_credentials
    connection.encrypted_tokens = None
    connection.status = "disconnected"
    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error(
            "Garmin credential update failed for user_id=%s (%s)",
            current_user.id,
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=503,
            detail="Не удалось безопасно сохранить данные Garmin.",
        ) from None

    return {"status": "saved"}


@router.get("/credentials")
def get_garmin_credential_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Returns only the current user's Garmin connection status."""
    connection = (
        db.query(GarminConnection)
        .filter(GarminConnection.user_id == current_user.id)
        .first()
    )
    configured = bool(
        connection is not None
        and connection.encrypted_credentials
    )
    return {
        "provider": "garmin",
        "configured": configured,
        "status": connection.status if configured else "disconnected",
    }


@router.get("/auto-sync")
def get_garmin_auto_sync_settings(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    connection = (
        db.query(GarminConnection)
        .filter(GarminConnection.user_id == current_user.id)
        .first()
    )
    return {
        "enabled": bool(connection and connection.auto_sync_enabled),
        "time_1": connection.auto_sync_time_1 if connection else "07:00",
        "time_2": connection.auto_sync_time_2 if connection else "22:00",
        "timezone": current_user.timezone,
        "configured": bool(
            connection
            and connection.encrypted_credentials
            and connection.encrypted_credentials.strip()
        ),
    }


@router.put("/auto-sync")
def update_garmin_auto_sync_settings(
    settings: GarminAutoSyncRequest,
    current_user: User = Depends(get_current_user),
    _: None = Depends(verify_csrf_token),
    __: None = Depends(verify_secure_transport),
    db: Session = Depends(get_db),
):
    if settings.time_1 == settings.time_2:
        raise HTTPException(
            status_code=422,
            detail="Время автоматической синхронизации должно различаться.",
        )

    connection = (
        db.query(GarminConnection)
        .filter(GarminConnection.user_id == current_user.id)
        .first()
    )
    if settings.enabled and not (
        connection
        and connection.encrypted_credentials
        and connection.encrypted_credentials.strip()
    ):
        raise HTTPException(
            status_code=409,
            detail="Сначала сохраните данные Garmin Connect.",
        )

    if connection is None:
        connection = GarminConnection(
            user_id=current_user.id,
            provider="garmin",
            status="disconnected",
        )
        db.add(connection)

    connection.auto_sync_enabled = settings.enabled
    connection.auto_sync_time_1 = settings.time_1
    connection.auto_sync_time_2 = settings.time_2
    connection.last_auto_sync_slot = None
    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error(
            "Garmin auto-sync settings update failed for user_id=%s (%s)",
            current_user.id,
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=503,
            detail="Не удалось сохранить расписание Garmin.",
        ) from None

    return {
        "enabled": connection.auto_sync_enabled,
        "time_1": connection.auto_sync_time_1,
        "time_2": connection.auto_sync_time_2,
        "timezone": current_user.timezone,
    }


@router.delete("/credentials")
def delete_garmin_credentials(
    current_user: User = Depends(get_current_user),
    _: None = Depends(verify_csrf_token),
    __: None = Depends(verify_secure_transport),
    db: Session = Depends(get_db),
):
    """Removes the current user's saved Garmin login."""
    connection = (
        db.query(GarminConnection)
        .filter(GarminConnection.user_id == current_user.id)
        .first()
    )
    if connection is not None:
        try:
            delete_user_garmin_tokens(current_user.id)
        except GarminCredentialsError as exc:
            logger.error(
                "Garmin token cleanup failed for user_id=%s (%s)",
                current_user.id,
                type(exc).__name__,
            )
            raise HTTPException(
                status_code=503,
                detail="Не удалось безопасно удалить сохранённые данные Garmin.",
            ) from None
        connection.encrypted_credentials = None
        connection.encrypted_tokens = None
        connection.status = "disconnected"
        connection.auto_sync_enabled = False
        try:
            db.commit()
        except SQLAlchemyError as exc:
            db.rollback()
            logger.error(
                "Garmin credential deletion failed for user_id=%s (%s)",
                current_user.id,
                type(exc).__name__,
            )
            raise HTTPException(
                status_code=503,
                detail="Не удалось безопасно удалить сохранённые данные Garmin.",
            ) from None

    return {"provider": "garmin", "configured": False}
