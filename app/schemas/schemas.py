from datetime import datetime
from typing import Optional, List
from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    model_validator,
)
from app.models.models import SegmentType, GroupType, RepetitionType


# ============================================================
# WORKOUT SCHEMAS
# ============================================================

class WorkoutData(BaseModel):
    """Common workout fields used for creation and updates."""

    title: Optional[str] = Field(
        default=None,
        min_length=1,
        max_length=255,
    )

    description: Optional[str] = None
    scheduled_time: Optional[datetime] = None

    status: Optional[str] = Field(
        default="planned",
        max_length=30,
    )

    training_type: Optional[str] = Field(
        default=None,
        max_length=100,
    )

    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None

    duration_seconds: Optional[int] = Field(
        default=None,
        ge=0,
    )

    distance_meters: Optional[float] = Field(
        default=None,
        ge=0,
    )

    calories: Optional[float] = Field(
        default=None,
        ge=0,
    )

    avg_heart_rate: Optional[float] = Field(
        default=None,
        ge=0,
        le=250,
    )

    max_heart_rate: Optional[float] = Field(
        default=None,
        ge=0,
        le=250,
    )

    avg_speed: Optional[float] = Field(
        default=None,
        ge=0,
    )

    max_speed: Optional[float] = Field(
        default=None,
        ge=0,
    )

    avg_pace_seconds_per_km: Optional[float] = Field(
        default=None,
        ge=0,
    )

    elevation_gain_meters: Optional[float] = Field(
        default=None,
        ge=0,
    )

    elevation_loss_meters: Optional[float] = Field(
        default=None,
        ge=0,
    )

    intensity: Optional[str] = Field(
        default=None,
        max_length=50,
    )

    perceived_exertion: Optional[float] = Field(
        default=None,
        ge=0,
        le=10,
    )

    notes: Optional[str] = None

    @model_validator(mode="after")
    def validate_workout_times(self):
        if (
            self.started_at is not None
            and self.ended_at is not None
            and self.ended_at < self.started_at
        ):
            raise ValueError(
                "ended_at cannot be earlier than started_at"
            )

        return self


class WorkoutCreate(WorkoutData):
    """Schema for creating a manual workout."""

    title: str = Field(
        min_length=1,
        max_length=255,
    )

class WorkoutUpdate(WorkoutData):
    """Schema for updating an existing workout."""

    pass


class Workout(WorkoutData):
    """Workout response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    owner_id: int
    duration_seconds: Optional[float] = Field(default=None, ge=0)

    source_id: Optional[int] = None
    external_id: Optional[str] = None

    created_at: datetime
    updated_at: datetime


# ============================================================
# USER SCHEMAS
# ============================================================

class UserBase(BaseModel):
    email: EmailStr
    full_name: Optional[str] = None


class UserCreate(UserBase):
    password: str = Field(min_length=8)


class User(UserBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    workouts: list[Workout] = Field(default_factory=list)


# ============================================================
# EXERCISE CATEGORY SCHEMAS
# ============================================================

class ExerciseCategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: Optional[str] = None


class ExerciseCategoryUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    description: Optional[str] = None


class ExerciseCategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: Optional[str] = None


# ============================================================
# EXERCISE SCHEMAS
# ============================================================

class ExerciseCreate(BaseModel):
    category_id: Optional[int] = Field(default=None, gt=0)

    name: str = Field(min_length=1, max_length=150)
    description: Optional[str] = None
    is_active: bool = True


class ExerciseUpdate(BaseModel):
    category_id: Optional[int] = Field(default=None, gt=0)
    name: Optional[str] = Field(default=None, min_length=1, max_length=150)
    description: Optional[str] = None
    is_active: Optional[bool] = None


class ExerciseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    category_id: Optional[int] = None
    owner_id: Optional[int] = None

    name: str
    description: Optional[str] = None
    is_active: bool


# ============================================================
# EXERCISE SET SCHEMAS (Универсальные подходы / раунды)
# ============================================================

class ExerciseSetCreate(BaseModel):
    set_number: Optional[int] = Field(default=None, gt=0)
    round_number: Optional[int] = Field(default=None, gt=0)
    circuit_number: Optional[int] = Field(default=None, gt=0)

    repetitions: Optional[int] = Field(default=None, ge=0)
    weight_kg: Optional[float] = Field(default=None, ge=0)

    duration_seconds: Optional[int] = Field(default=None, ge=0)
    distance_meters: Optional[float] = Field(default=None, ge=0)
    rest_seconds: Optional[int] = Field(default=None, ge=0)

    perceived_exertion: Optional[float] = Field(
        default=None,
        ge=0,
        le=10,
    )

    notes: Optional[str] = None


class ExerciseSetUpdate(BaseModel):
    set_number: Optional[int] = Field(default=None, gt=0)
    round_number: Optional[int] = Field(default=None, gt=0)
    circuit_number: Optional[int] = Field(default=None, gt=0)

    repetitions: Optional[int] = Field(default=None, ge=0)
    weight_kg: Optional[float] = Field(default=None, ge=0)

    duration_seconds: Optional[int] = Field(default=None, ge=0)
    distance_meters: Optional[float] = Field(default=None, ge=0)
    rest_seconds: Optional[int] = Field(default=None, ge=0)

    perceived_exertion: Optional[float] = Field(
        default=None,
        ge=0,
        le=10,
    )

    notes: Optional[str] = None


class ExerciseSetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    workout_exercise_id: int

    set_number: Optional[int] = None
    round_number: Optional[int] = None
    circuit_number: Optional[int] = None

    repetitions: Optional[int] = None
    weight_kg: Optional[float] = None

    duration_seconds: Optional[int] = None
    distance_meters: Optional[float] = None
    rest_seconds: Optional[int] = None

    perceived_exertion: Optional[float] = None
    notes: Optional[str] = None


# ============================================================
# WORKOUT EXERCISE SCHEMAS
# ============================================================

class WorkoutExerciseCreate(BaseModel):
    exercise_id: Optional[int] = Field(default=None, gt=0)
    group_id: Optional[int] = Field(default=None, gt=0)

    exercise_name: str = Field(min_length=1, max_length=150)
    order_index: int = Field(default=0, ge=0)

    notes: Optional[str] = None

    sets: list[ExerciseSetCreate] = Field(default_factory=list)


class WorkoutExerciseUpdate(BaseModel):
    exercise_id: Optional[int] = Field(default=None, gt=0)
    group_id: Optional[int] = Field(default=None, gt=0)

    exercise_name: Optional[str] = Field(
        default=None,
        min_length=1,
        max_length=150,
    )

    order_index: Optional[int] = Field(default=None, ge=0)
    notes: Optional[str] = None


class WorkoutExerciseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    segment_id: int
    group_id: Optional[int] = None
    exercise_id: Optional[int] = None

    exercise_name: str
    order_index: int
    notes: Optional[str] = None

    sets: list[ExerciseSetResponse] = Field(default_factory=list)


# ============================================================
# WORKOUT EXERCISE GROUP SCHEMAS (Суперсеты / Круги)
# ============================================================

class WorkoutExerciseGroupCreate(BaseModel):
    group_type: GroupType
    name: Optional[str] = Field(default=None, max_length=255)
    rounds_count: Optional[int] = Field(default=1, gt=0)
    rest_seconds: Optional[int] = Field(default=None, ge=0)
    order_index: Optional[int] = Field(default=0, ge=0)
    exercises: list[WorkoutExerciseCreate] = Field(default_factory=list)


class WorkoutExerciseGroupResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    segment_id: int
    group_type: GroupType
    name: Optional[str] = None
    rounds_count: int
    rest_seconds: Optional[int] = None
    order_index: int
    exercises: list[WorkoutExerciseResponse] = Field(default_factory=list)


# ============================================================
# WORKOUT SEGMENT SCHEMAS (Блоки тренировки)
# ============================================================

class WorkoutSegmentCreate(BaseModel):
    discipline_id: Optional[int] = None
    segment_type: SegmentType
    name: str = Field(min_length=1, max_length=255)
    order_index: Optional[int] = Field(default=0, ge=0)
    duration_seconds: Optional[int] = Field(default=None, ge=0)
    notes: Optional[str] = None
    
    # Параметры быстрого ввода раундов / интервалов
    repetition_type: Optional[RepetitionType] = None
    planned_count: Optional[int] = Field(default=None, gt=0)
    item_duration_seconds: Optional[int] = Field(default=None, ge=0)
    rest_seconds: Optional[int] = Field(default=None, ge=0)
    activity_mode: Optional[str] = Field(default=None, max_length=100)


class WorkoutSegmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    workout_id: int
    discipline_id: Optional[int] = None
    segment_type: SegmentType
    name: str
    order_index: int
    duration_seconds: Optional[int] = None
    notes: Optional[str] = None

    repetition_type: Optional[RepetitionType] = None
    planned_count: Optional[int] = None
    item_duration_seconds: Optional[int] = None
    rest_seconds: Optional[int] = None
    activity_mode: Optional[str] = None

    groups: list[WorkoutExerciseGroupResponse] = Field(default_factory=list)
    exercises: list[WorkoutExerciseResponse] = Field(default_factory=list)


# ============================================================
# WORKOUT DETAIL SCHEMA
# ============================================================

class WorkoutDetail(Workout):
    """Workout response including segments, groups, exercises, and sets."""

    segments: list[WorkoutSegmentResponse] = Field(
        default_factory=list
    )