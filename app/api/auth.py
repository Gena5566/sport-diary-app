import hmac
import logging
import os
import secrets
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from dotenv import load_dotenv

load_dotenv()

import jwt
from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr, Field
from pwdlib import PasswordHash
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import (
    DailyHealthSummary,
    Exercise,
    ExerciseSet,
    GarminActivityDetails,
    GarminActivitySet,
    GarminConnection,
    HealthMeasurement,
    SleepSession,
    SourcePayload,
    SyncCursor,
    SyncRun,
    User,
    Workout,
    WorkoutExercise,
    WorkoutExerciseGroup,
    WorkoutMatch,
    WorkoutSegment,
)
from app.models.ai_coach import (
    AthleteObservation,
    AthleteProfile,
    CoachAnalysis,
    CoachRecommendation,
)
from app.models.user_credentials import UserServiceCredential
from app.services.garmin_credentials import (
    GarminCredentialsError,
    delete_user_garmin_tokens,
)


router = APIRouter(prefix="/auth", tags=["auth"])
logger = logging.getLogger(__name__)

password_hasher = PasswordHash.recommended()

ACCESS_COOKIE = "access_token"
CSRF_COOKIE = "csrf_token"
CSRF_HEADER = "X-CSRF-Token"

SECRET_KEY = os.getenv("SECRET_KEY", "")
ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(
    os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
)
COOKIE_SECURE = os.getenv(
    "COOKIE_SECURE",
    "true" if os.getenv("VERCEL") == "1" else "false",
).lower() == "true"

if not SECRET_KEY:
    raise RuntimeError("SECRET_KEY не задан в окружении.")

if ALGORITHM != "HS256":
    raise RuntimeError("Для авторизации разрешён только алгоритм HS256.")

if ACCESS_TOKEN_EXPIRE_MINUTES <= 0:
    raise RuntimeError("ACCESS_TOKEN_EXPIRE_MINUTES должен быть больше нуля.")


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=1024)
    full_name: str | None = Field(default=None, max_length=255)
    preferred_language: str = Field(default="en", pattern="^(en|ru|uk)$")


class LanguageUpdateRequest(BaseModel):
    preferred_language: str = Field(pattern="^(en|ru|uk)$")


class TimezoneUpdateRequest(BaseModel):
    timezone: str = Field(min_length=1, max_length=64)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=1024)


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=1024)
    new_password: str = Field(min_length=12, max_length=1024)


class AccountDeleteRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=1024)


class UserResponse(BaseModel):
    id: int
    email: str
    full_name: str | None
    timezone: str
    preferred_language: str


class AuthenticatedUserResponse(UserResponse):
    streak_days: int


def _training_streak_days(
    db: Session,
    user: User,
    today: datetime | None = None,
) -> int:
    try:
        user_timezone = ZoneInfo(user.timezone)
    except ZoneInfoNotFoundError:
        logger.error(
            "Invalid timezone configured for user_id=%s: %s",
            user.id,
            user.timezone,
        )
        user_timezone = timezone.utc

    today_local = (
        today.astimezone(user_timezone).date()
        if today is not None
        else datetime.now(user_timezone).date()
    )
    workouts = (
        db.query(Workout.started_at, Workout.scheduled_time)
        .filter(
            Workout.owner_id == user.id,
            Workout.status == "completed",
        )
        .order_by(
            func.coalesce(Workout.started_at, Workout.scheduled_time).desc()
        )
        .yield_per(100)
    )

    streak = 0
    expected_date = None
    for started_at, scheduled_time in workouts:
        workout_time = started_at or scheduled_time
        if workout_time is None:
            continue
        if workout_time.tzinfo is None:
            workout_time = workout_time.replace(tzinfo=timezone.utc)
        workout_date = workout_time.astimezone(user_timezone).date()
        if workout_date > today_local:
            continue

        if expected_date is None:
            if workout_date not in {
                today_local,
                today_local - timedelta(days=1),
            }:
                return 0
            streak = 1
            expected_date = workout_date - timedelta(days=1)
            continue

        if workout_date > expected_date:
            continue
        if workout_date < expected_date:
            break

        streak += 1
        expected_date -= timedelta(days=1)
    return streak


def create_access_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)

    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": expires_at,
        "type": "access",
    }

    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def set_auth_cookies(response: Response, user_id: int) -> None:
    access_token = create_access_token(user_id)
    csrf_token = secrets.token_urlsafe(32)
    max_age = ACCESS_TOKEN_EXPIRE_MINUTES * 60

    response.set_cookie(
        key=ACCESS_COOKIE,
        value=access_token,
        max_age=max_age,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        path="/",
    )
    response.set_cookie(
        key=CSRF_COOKIE,
        value=csrf_token,
        max_age=max_age,
        httponly=False,
        secure=COOKIE_SECURE,
        samesite="lax",
        path="/",
    )


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> User:
    token = request.cookies.get(ACCESS_COOKIE)

    if not token:
        raise HTTPException(
            status_code=401,
            detail="Требуется авторизация.",
        )

    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM],
            options={"require": ["sub", "exp", "iat", "type"]},
        )

        if payload.get("type") != "access":
            raise jwt.InvalidTokenError("Invalid token type")

        user_id = int(payload["sub"])

        if user_id <= 0:
            raise jwt.InvalidTokenError("Invalid user id")

    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise HTTPException(
            status_code=401,
            detail="Сессия недействительна или истекла.",
        )

    user = db.query(User).filter(User.id == user_id).first()

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Пользователь сессии не найден.",
        )

    return user


def get_optional_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> User | None:
    """Возвращает текущего пользователя, если авторизован, или None при отсутствии/невалидности сессии."""
    token = request.cookies.get(ACCESS_COOKIE)

    if not token:
        return None

    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM],
            options={"require": ["sub", "exp", "iat", "type"]},
        )

        if payload.get("type") != "access":
            return None

        user_id = int(payload["sub"])

        if user_id <= 0:
            return None

    except (jwt.InvalidTokenError, ValueError, TypeError):
        return None

    return db.query(User).filter(User.id == user_id).first()


def verify_csrf_token(
    request: Request,
    x_csrf_token: str | None = Header(default=None, alias=CSRF_HEADER),
) -> None:
    cookie_token = request.cookies.get(CSRF_COOKIE)

    if (
        not cookie_token
        or not x_csrf_token
        or not hmac.compare_digest(cookie_token, x_csrf_token)
    ):
        raise HTTPException(
            status_code=403,
            detail="CSRF-проверка не пройдена.",
        )


def verify_secure_transport(request: Request) -> None:
    host = request.url.hostname
    local_hosts = {"localhost", "127.0.0.1", "::1", "testserver"}
    if request.url.scheme != "https" and host not in local_hosts:
        raise HTTPException(
            status_code=400,
            detail="Передача учётных данных разрешена только по HTTPS.",
        )


@router.post("/register", response_model=UserResponse, status_code=201)
def register(
    payload: RegisterRequest,
    response: Response,
    db: Session = Depends(get_db),
):
    email = str(payload.email).strip().lower()

    existing_user = (
        db.query(User)
        .filter(User.email == email)
        .first()
    )

    if existing_user is not None:
        raise HTTPException(
            status_code=409,
            detail="Пользователь с таким email уже зарегистрирован.",
        )

    full_name = (
        payload.full_name.strip()
        if payload.full_name and payload.full_name.strip()
        else None
    )

    user = User(
        email=email,
        hashed_password=password_hasher.hash(payload.password),
        full_name=full_name,
        timezone="Europe/Kyiv",
        preferred_language=payload.preferred_language,
    )

    try:
        db.add(user)
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Пользователь с таким email уже зарегистрирован.",
        )

    access_token = create_access_token(user.id)
    csrf_token = secrets.token_urlsafe(32)

    response.set_cookie(
        key=ACCESS_COOKIE,
        value=access_token,
        max_age=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        path="/",
    )

    response.set_cookie(
        key=CSRF_COOKIE,
        value=csrf_token,
        max_age=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        httponly=False,
        secure=COOKIE_SECURE,
        samesite="lax",
        path="/",
    )

    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        timezone=user.timezone,
        preferred_language=user.preferred_language,
    )


@router.post("/login", response_model=UserResponse)
def login(
    payload: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
):
    email = str(payload.email).strip().lower()

    user = (
        db.query(User)
        .filter(User.email == email)
        .first()
    )

    if (
        user is None
        or not user.hashed_password
        or not password_hasher.verify(
            payload.password,
            user.hashed_password,
        )
    ):
        raise HTTPException(
            status_code=401,
            detail="Неверный email или пароль.",
        )

    access_token = create_access_token(user.id)
    csrf_token = secrets.token_urlsafe(32)

    response.set_cookie(
        key=ACCESS_COOKIE,
        value=access_token,
        max_age=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        path="/",
    )

    response.set_cookie(
        key=CSRF_COOKIE,
        value=csrf_token,
        max_age=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        httponly=False,
        secure=COOKIE_SECURE,
        samesite="lax",
        path="/",
    )

    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        timezone=user.timezone,
        preferred_language=user.preferred_language,
    )


@router.post("/logout")
def logout(
    response: Response,
    _: None = Depends(verify_csrf_token),
):
    response.delete_cookie(
        key=ACCESS_COOKIE,
        path="/",
        secure=COOKIE_SECURE,
        httponly=True,
        samesite="lax",
    )

    response.delete_cookie(
        key=CSRF_COOKIE,
        path="/",
        secure=COOKIE_SECURE,
        httponly=False,
        samesite="lax",
    )

    return {"status": "success", "message": "Сессия завершена."}


@router.post("/password")
def change_password(
    payload: PasswordChangeRequest,
    response: Response,
    current_user: User = Depends(get_current_user),
    _: None = Depends(verify_csrf_token),
    __: None = Depends(verify_secure_transport),
    db: Session = Depends(get_db),
):
    if not password_hasher.verify(
        payload.current_password,
        current_user.hashed_password,
    ):
        raise HTTPException(
            status_code=400,
            detail="Текущий пароль указан неверно.",
        )

    current_user.hashed_password = password_hasher.hash(
        payload.new_password
    )
    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error(
            "Password update failed for user_id=%s (%s)",
            current_user.id,
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=503,
            detail="Не удалось безопасно обновить пароль.",
        ) from None

    set_auth_cookies(response, current_user.id)
    return {"status": "updated"}


def _delete_user_data(db: Session, user_id: int) -> None:
    workout_ids = [
        row[0]
        for row in db.query(Workout.id)
        .filter(Workout.owner_id == user_id)
        .all()
    ]

    if workout_ids:
        segment_ids = [
            row[0]
            for row in db.query(WorkoutSegment.id)
            .filter(WorkoutSegment.workout_id.in_(workout_ids))
            .all()
        ]
        exercise_ids = [
            row[0]
            for row in db.query(WorkoutExercise.id)
            .filter(WorkoutExercise.segment_id.in_(segment_ids))
            .all()
        ]

        db.query(WorkoutMatch).filter(
            (WorkoutMatch.manual_workout_id.in_(workout_ids))
            | (WorkoutMatch.source_workout_id.in_(workout_ids))
        ).delete(synchronize_session=False)
        if exercise_ids:
            db.query(ExerciseSet).filter(
                ExerciseSet.workout_exercise_id.in_(exercise_ids)
            ).delete(synchronize_session=False)
        if segment_ids:
            db.query(WorkoutExercise).filter(
                WorkoutExercise.segment_id.in_(segment_ids)
            ).delete(synchronize_session=False)
            db.query(WorkoutExerciseGroup).filter(
                WorkoutExerciseGroup.segment_id.in_(segment_ids)
            ).delete(synchronize_session=False)
            db.query(WorkoutSegment).filter(
                WorkoutSegment.id.in_(segment_ids)
            ).delete(synchronize_session=False)
        db.query(GarminActivityDetails).filter(
            GarminActivityDetails.workout_id.in_(workout_ids)
        ).delete(synchronize_session=False)
        db.query(GarminActivitySet).filter(
            GarminActivitySet.workout_id.in_(workout_ids)
        ).delete(synchronize_session=False)
        db.query(Workout).filter(
            Workout.id.in_(workout_ids)
        ).delete(synchronize_session=False)

    owned_exercises = db.query(Exercise.id).filter(
        Exercise.owner_id == user_id
    )
    db.query(WorkoutExercise).filter(
        WorkoutExercise.exercise_id.in_(owned_exercises)
    ).update(
        {WorkoutExercise.exercise_id: None},
        synchronize_session=False,
    )
    db.query(Exercise).filter(
        Exercise.owner_id == user_id
    ).delete(synchronize_session=False)

    connection_ids = [
        row[0]
        for row in db.query(GarminConnection.id)
        .filter(GarminConnection.user_id == user_id)
        .all()
    ]
    if connection_ids:
        db.query(SyncCursor).filter(
            SyncCursor.connection_id.in_(connection_ids)
        ).delete(synchronize_session=False)
        db.query(SyncRun).filter(
            SyncRun.connection_id.in_(connection_ids)
        ).delete(synchronize_session=False)
        db.query(GarminConnection).filter(
            GarminConnection.id.in_(connection_ids)
        ).delete(synchronize_session=False)

    for model, column in (
        (AthleteProfile, AthleteProfile.owner_id),
        (AthleteObservation, AthleteObservation.owner_id),
        (CoachRecommendation, CoachRecommendation.owner_id),
        (CoachAnalysis, CoachAnalysis.owner_id),
        (UserServiceCredential, UserServiceCredential.user_id),
        (DailyHealthSummary, DailyHealthSummary.user_id),
        (HealthMeasurement, HealthMeasurement.user_id),
        (SleepSession, SleepSession.user_id),
        (SourcePayload, SourcePayload.user_id),
    ):
        db.query(model).filter(column == user_id).delete(
            synchronize_session=False
        )


@router.post("/account/delete")
def delete_account(
    payload: AccountDeleteRequest,
    response: Response,
    current_user: User = Depends(get_current_user),
    _: None = Depends(verify_csrf_token),
    __: None = Depends(verify_secure_transport),
    db: Session = Depends(get_db),
):
    if not password_hasher.verify(
        payload.current_password,
        current_user.hashed_password,
    ):
        raise HTTPException(
            status_code=400,
            detail="Текущий пароль указан неверно.",
        )

    try:
        delete_user_garmin_tokens(current_user.id)
    except GarminCredentialsError as exc:
        logger.error(
            "Garmin token cleanup failed during account deletion for user_id=%s (%s)",
            current_user.id,
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=503,
            detail="Не удалось безопасно удалить данные аккаунта.",
        ) from None

    user_id = current_user.id
    try:
        _delete_user_data(db, user_id)
        db.query(User).filter(User.id == user_id).delete(
            synchronize_session=False
        )
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        logger.error(
            "Account deletion failed for user_id=%s (%s)",
            user_id,
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=503,
            detail="Не удалось безопасно удалить данные аккаунта.",
        ) from None

    response.delete_cookie(
        key=ACCESS_COOKIE,
        path="/",
        secure=COOKIE_SECURE,
        httponly=True,
        samesite="lax",
    )
    response.delete_cookie(
        key=CSRF_COOKIE,
        path="/",
        secure=COOKIE_SECURE,
        httponly=False,
        samesite="lax",
    )
    return {"status": "deleted"}


@router.get("/me", response_model=AuthenticatedUserResponse)
def get_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return AuthenticatedUserResponse(
        id=current_user.id,
        email=current_user.email,
        full_name=current_user.full_name,
        timezone=current_user.timezone,
        preferred_language=current_user.preferred_language,
        streak_days=_training_streak_days(db, current_user),
    )


@router.put("/language", response_model=UserResponse)
def update_language(
    payload: LanguageUpdateRequest,
    current_user: User = Depends(get_current_user),
    _: None = Depends(verify_csrf_token),
    db: Session = Depends(get_db),
):
    current_user.preferred_language = payload.preferred_language
    try:
        db.commit()
        db.refresh(current_user)
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception(
            "Could not update preferred language for user_id=%s",
            current_user.id,
        )
        raise HTTPException(
            status_code=500,
            detail="Could not update language preference.",
        ) from exc

    return UserResponse(
        id=current_user.id,
        email=current_user.email,
        full_name=current_user.full_name,
        timezone=current_user.timezone,
        preferred_language=current_user.preferred_language,
    )


@router.put("/timezone", response_model=UserResponse)
def update_timezone(
    payload: TimezoneUpdateRequest,
    current_user: User = Depends(get_current_user),
    _: None = Depends(verify_csrf_token),
    db: Session = Depends(get_db),
):
    try:
        ZoneInfo(payload.timezone)
    except (ValueError, ZoneInfoNotFoundError):
        raise HTTPException(
            status_code=422,
            detail="Unsupported timezone.",
        ) from None

    current_user.timezone = payload.timezone
    garmin_connection = (
        db.query(GarminConnection)
        .filter(GarminConnection.user_id == current_user.id)
        .first()
    )
    if garmin_connection is not None:
        garmin_connection.last_auto_sync_slot = None
    try:
        db.commit()
        db.refresh(current_user)
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception(
            "Could not update timezone for user_id=%s",
            current_user.id,
        )
        raise HTTPException(
            status_code=500,
            detail="Could not update timezone preference.",
        ) from exc

    return UserResponse(
        id=current_user.id,
        email=current_user.email,
        full_name=current_user.full_name,
        timezone=current_user.timezone,
        preferred_language=current_user.preferred_language,
    )
