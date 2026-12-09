from datetime import date, datetime, time
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.api.auth import get_current_user, verify_csrf_token
from app.core.database import get_db
from app.models.models import DataSource, HealthMeasurement, User

router = APIRouter(prefix="/wellbeing", tags=["wellbeing"])


class DailyWellbeingInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sleep_duration_hours: float | None = Field(default=None, ge=0, le=24)
    sleep_quality: int | None = Field(default=None, ge=1, le=5)
    sleep_onset: str | None = Field(
        default=None,
        pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$",
    )
    wake_time: str | None = Field(
        default=None,
        pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$",
    )
    readiness: int | None = Field(default=None, ge=1, le=10)
    fatigue: int | None = Field(default=None, ge=1, le=10)
    muscle_soreness: int | None = Field(default=None, ge=1, le=10)
    resting_heart_rate: float | None = Field(default=None, ge=25, le=250)
    hrv_ms: float | None = Field(default=None, ge=0, le=300)
    stress_level: float | None = Field(default=None, ge=0, le=100)
    spo2_percent: float | None = Field(default=None, ge=50, le=100)
    body_temperature_celsius: float | None = Field(
        default=None,
        ge=30,
        le=45,
    )
    steps: int | None = Field(default=None, ge=0)
    calories: float | None = Field(default=None, ge=0)
    distance_km: float | None = Field(default=None, ge=0)
    active_minutes: float | None = Field(default=None, ge=0)


MEASUREMENT_FIELDS = {
    "sleep_duration_hours": ("Сон: продолжительность", "ч"),
    "sleep_quality": ("Сон: качество", "1-5"),
    "sleep_onset": ("Сон: время засыпания", None),
    "wake_time": ("Сон: время пробуждения", None),
    "readiness": ("Самочувствие: готовность", "1-10"),
    "fatigue": ("Самочувствие: усталость", "1-10"),
    "muscle_soreness": ("Самочувствие: мышечная боль", "1-10"),
    "resting_heart_rate": ("ЧСС покоя", "уд/мин"),
    "hrv_ms": ("HRV", "мс"),
    "stress_level": ("Стресс", "баллы"),
    "spo2_percent": ("SpO₂", "%"),
    "body_temperature_celsius": ("Температура тела", "°C"),
    "steps": ("Шаги", "шагов"),
    "calories": ("Калории", "ккал"),
    "distance_km": ("Дистанция", "км"),
    "active_minutes": ("Активное время", "мин"),
}
METRIC_TYPES = {
    field: f"wellbeing_{field}"
    for field in MEASUREMENT_FIELDS
}


def _manual_source(db: Session) -> DataSource:
    source = (
        db.query(DataSource)
        .filter(DataSource.code == "manual")
        .first()
    )
    if source is not None:
        if not source.is_active:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Ручной источник данных отключён.",
            )
        return source

    source = DataSource(
        code="manual",
        name="Ручной ввод",
        description="Показатели, внесённые пользователем",
        is_active=True,
    )
    db.add(source)
    db.flush()
    return source


def _read_day(
    db: Session,
    user_id: int,
    measurement_date: date,
) -> dict:
    start = datetime.combine(measurement_date, time.min)
    end = datetime.combine(measurement_date, time.max)
    rows = (
        db.query(HealthMeasurement, DataSource)
        .join(DataSource, DataSource.id == HealthMeasurement.source_id)
        .filter(
            HealthMeasurement.user_id == user_id,
            DataSource.code == "manual",
            HealthMeasurement.measured_at >= start,
            HealthMeasurement.measured_at <= end,
            HealthMeasurement.metric_type.in_(METRIC_TYPES.values()),
        )
        .order_by(HealthMeasurement.measured_at.desc())
        .all()
    )
    reverse_metric_types = {
        metric_type: field
        for field, metric_type in METRIC_TYPES.items()
    }
    measurements = {}
    for measurement, source in rows:
        field = reverse_metric_types[measurement.metric_type]
        if field in measurements:
            continue
        measurements[field] = {
            "value": (
                measurement.value_numeric
                if measurement.value_numeric is not None
                else measurement.value_text
            ),
            "label": MEASUREMENT_FIELDS[field][0],
            "unit": measurement.unit,
            "source": source.code,
            "measured_at": measurement.measured_at.isoformat(),
        }
    return {
        "date": measurement_date.isoformat(),
        "measurements": measurements,
    }


@router.get("")
def get_daily_wellbeing(
    measurement_date: date | None = Query(default=None, alias="date"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _read_day(
        db,
        current_user.id,
        measurement_date or date.today(),
    )


@router.put("")
def save_daily_wellbeing(
    payload: DailyWellbeingInput,
    measurement_date: date = Query(..., alias="date"),
    current_user: User = Depends(get_current_user),
    _: None = Depends(verify_csrf_token),
    db: Session = Depends(get_db),
):
    values = payload.model_dump(exclude_none=True)
    if not values:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Заполните хотя бы один показатель.",
        )

    source = _manual_source(db)
    measured_at = datetime.combine(measurement_date, time(hour=12))
    omitted_metric_types = [
        metric_type
        for field, metric_type in METRIC_TYPES.items()
        if field not in values
    ]
    if omitted_metric_types:
        (
            db.query(HealthMeasurement)
            .filter(
                HealthMeasurement.user_id == current_user.id,
                HealthMeasurement.source_id == source.id,
                HealthMeasurement.metric_type.in_(omitted_metric_types),
                HealthMeasurement.measured_at >= datetime.combine(
                    measurement_date,
                    time.min,
                ),
                HealthMeasurement.measured_at <= datetime.combine(
                    measurement_date,
                    time.max,
                ),
            )
            .delete(synchronize_session=False)
        )

    for field, value in values.items():
        metric_type = METRIC_TYPES[field]
        existing = (
            db.query(HealthMeasurement)
            .filter(
                HealthMeasurement.user_id == current_user.id,
                HealthMeasurement.source_id == source.id,
                HealthMeasurement.metric_type == metric_type,
                HealthMeasurement.measured_at >= datetime.combine(
                    measurement_date,
                    time.min,
                ),
                HealthMeasurement.measured_at <= datetime.combine(
                    measurement_date,
                    time.max,
                ),
            )
            .first()
        )
        if existing is None:
            existing = HealthMeasurement(
                user_id=current_user.id,
                source_id=source.id,
                metric_type=metric_type,
            )
            db.add(existing)
        _, unit = MEASUREMENT_FIELDS[field]
        existing.value_numeric = (
            float(value) if isinstance(value, (int, float)) else None
        )
        existing.value_text = (
            str(value) if isinstance(value, str) else None
        )
        existing.unit = unit
        existing.measured_at = measured_at
        existing.period_start = measured_at
        existing.period_end = measured_at

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise

    return _read_day(db, current_user.id, measurement_date)
