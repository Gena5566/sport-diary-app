from datetime import datetime, timezone
import enum
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Enum as SQLEnum,
    text,
)
from sqlalchemy.orm import relationship

from app.core.database import Base


# SQLite stores these values without timezone information.
# Convention: all datetime values passed to the database are UTC.
def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ============================================================
# 1. USERS
# ============================================================

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True)
    hashed_password = Column(String)
    full_name = Column(String)

    timezone = Column(String(64), nullable=False, default="Europe/Kyiv")
    preferred_language = Column(
        String(2),
        nullable=False,
        default="en",
        server_default="en",
    )
    created_at = Column(DateTime, nullable=False, default=utc_now)

    workouts = relationship("Workout", back_populates="owner")
    garmin_connection = relationship(
        "GarminConnection",
        back_populates="user",
        uselist=False,
    )


# ============================================================
# 2. DATA SOURCES
# ============================================================

class DataSource(Base):
    __tablename__ = "data_sources"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(50), nullable=False, unique=True, index=True)
    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=utc_now)

    workouts = relationship("Workout", back_populates="source")


# ============================================================
# 3. GARMIN CONNECTIONS
# ============================================================

class GarminConnection(Base):
    __tablename__ = "garmin_connections"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
        unique=True,
    )

    provider = Column(String(50), nullable=False, default="garmin")
    status = Column(String(30), nullable=False, default="disconnected")

    encrypted_credentials = Column(Text, nullable=True)
    encrypted_tokens = Column(Text, nullable=True)

    auto_sync_enabled = Column(Boolean, nullable=False, default=False)
    auto_sync_time_1 = Column(String(5), nullable=False, default="07:00")
    auto_sync_time_2 = Column(String(5), nullable=False, default="22:00")
    last_auto_sync_slot = Column(String(16), nullable=True)

    last_sync_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utc_now)
    updated_at = Column(
        DateTime,
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    user = relationship("User", back_populates="garmin_connection")
    sync_runs = relationship("SyncRun", back_populates="connection")
    sync_cursors = relationship("SyncCursor", back_populates="connection")


# ============================================================
# 4. SYNC RUNS
# ============================================================

class SyncRun(Base):
    __tablename__ = "sync_runs"

    id = Column(Integer, primary_key=True, index=True)
    connection_id = Column(
        Integer,
        ForeignKey("garmin_connections.id"),
        nullable=True,
    )
    source_id = Column(
        Integer,
        ForeignKey("data_sources.id"),
        nullable=False,
    )

    started_at = Column(DateTime, nullable=False, default=utc_now)
    finished_at = Column(DateTime, nullable=True)

    status = Column(String(30), nullable=False, default="running")
    imported_count = Column(Integer, nullable=False, default=0)
    updated_count = Column(Integer, nullable=False, default=0)
    error_message = Column(Text, nullable=True)

    connection = relationship("GarminConnection", back_populates="sync_runs")


# ============================================================
# 5. SYNC CURSORS
# ============================================================

class SyncCursor(Base):
    __tablename__ = "sync_cursors"

    id = Column(Integer, primary_key=True, index=True)
    connection_id = Column(
        Integer,
        ForeignKey("garmin_connections.id"),
        nullable=False,
    )

    data_type = Column(String(100), nullable=False)
    cursor_value = Column(Text, nullable=True)
    last_successful_sync_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, nullable=False, default=utc_now)

    connection = relationship("GarminConnection", back_populates="sync_cursors")

    __table_args__ = (
        UniqueConstraint(
            "connection_id",
            "data_type",
            name="uq_sync_cursor_connection_data_type",
        ),
    )


class GarminSyncJob(Base):
    __tablename__ = "garmin_sync_jobs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    status = Column(String(30), nullable=False, default="queued")
    stage = Column(String(30), nullable=False, default="activities")
    activity_offset = Column(Integer, nullable=False, default=0)
    metric_index = Column(Integer, nullable=False, default=0)
    had_errors = Column(Boolean, nullable=False, default=False)
    lock_until = Column(DateTime, nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utc_now)
    updated_at = Column(DateTime, nullable=False, default=utc_now)
    finished_at = Column(DateTime, nullable=True)

    __table_args__ = (
        Index(
            "uq_garmin_sync_jobs_active_user",
            "user_id",
            unique=True,
            postgresql_where=text("status IN ('queued', 'running')"),
            sqlite_where=text("status IN ('queued', 'running')"),
        ),
    )


# ============================================================
# 6. WORKOUTS
# ============================================================

class Workout(Base):
    __tablename__ = "workouts"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, index=True)
    description = Column(Text, nullable=True)
    scheduled_time = Column(DateTime, default=utc_now)
    status = Column(String, default="planned")
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    source_id = Column(Integer, ForeignKey("data_sources.id"), nullable=True)
    external_id = Column(String(255), nullable=True)

    training_type = Column(String(100), nullable=True)

    started_at = Column(DateTime, nullable=True)
    ended_at = Column(DateTime, nullable=True)
    duration_seconds = Column(Integer, nullable=True)

    distance_meters = Column(Float, nullable=True)
    calories = Column(Float, nullable=True)

    avg_heart_rate = Column(Float, nullable=True)
    max_heart_rate = Column(Float, nullable=True)

    avg_speed = Column(Float, nullable=True)
    max_speed = Column(Float, nullable=True)
    avg_pace_seconds_per_km = Column(Float, nullable=True)

    elevation_gain_meters = Column(Float, nullable=True)
    elevation_loss_meters = Column(Float, nullable=True)

    intensity = Column(String(50), nullable=True)
    perceived_exertion = Column(Float, nullable=True)

    notes = Column(Text, nullable=True)

    created_at = Column(DateTime, nullable=False, default=utc_now)
    updated_at = Column(
        DateTime,
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    owner = relationship("User", back_populates="workouts")
    source = relationship("DataSource", back_populates="workouts")

    garmin_details = relationship(
        "GarminActivityDetails",
        back_populates="workout",
        uselist=False,
        cascade="all, delete-orphan",
    )

    garmin_sets = relationship(
        "GarminActivitySet",
        back_populates="workout",
        cascade="all, delete-orphan",
        order_by="GarminActivitySet.message_index",
    )

    
    # Новая связь с сегментами тренировки
    segments = relationship(
        "WorkoutSegment",
        back_populates="workout",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index(
            "uq_workout_owner_source_external_id",
            "owner_id",
            "source_id",
            "external_id",
            unique=True,
        ),
        Index("ix_workouts_owner_started_at", "owner_id", "started_at"),
        Index("ix_workouts_training_type", "training_type"),
    )


# ============================================================
# 7. WORKOUT MATCHES
# ============================================================

class GarminActivityDetails(Base):
    __tablename__ = "garmin_activity_details"

    id = Column(Integer, primary_key=True, index=True)

    workout_id = Column(
        Integer,
        ForeignKey("workouts.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )

    aerobic_training_effect = Column(Float, nullable=True)
    anaerobic_training_effect = Column(Float, nullable=True)
    training_benefit = Column(String(255), nullable=True)

    min_elevation_meters = Column(Float, nullable=True)
    max_elevation_meters = Column(Float, nullable=True)
    avg_elevation_meters = Column(Float, nullable=True)

    min_temperature_celsius = Column(Float, nullable=True)
    max_temperature_celsius = Column(Float, nullable=True)
    avg_temperature_celsius = Column(Float, nullable=True)

    hr_zone_1_seconds = Column(Integer, nullable=True)
    hr_zone_2_seconds = Column(Integer, nullable=True)
    hr_zone_3_seconds = Column(Integer, nullable=True)
    hr_zone_4_seconds = Column(Integer, nullable=True)
    hr_zone_5_seconds = Column(Integer, nullable=True)

    hr_zones = Column(JSON, nullable=True)

    raw_activity_details = Column(JSON, nullable=True)
    raw_weather = Column(JSON, nullable=True)
    raw_hr_zones = Column(JSON, nullable=True)

    fetched_at = Column(DateTime, nullable=True)

    # Независимое состояние получения каждого ресурса Garmin.
    summary_status = Column(
        String(20), nullable=False, default="pending",
        server_default="pending",
    )
    summary_attempted_at = Column(DateTime, nullable=True)
    summary_error = Column(Text, nullable=True)

    activity_details_status = Column(
        String(20), nullable=False, default="pending",
        server_default="pending",
    )
    activity_details_attempted_at = Column(DateTime, nullable=True)
    activity_details_error = Column(Text, nullable=True)

    weather_status = Column(
        String(20), nullable=False, default="pending",
        server_default="pending",
    )
    weather_attempted_at = Column(DateTime, nullable=True)
    weather_error = Column(Text, nullable=True)

    hr_zones_status = Column(
        String(20), nullable=False, default="pending",
        server_default="pending",
    )
    hr_zones_attempted_at = Column(DateTime, nullable=True)
    hr_zones_error = Column(Text, nullable=True)

    exercise_sets_status = Column(
        String(20), nullable=False, default="pending",
        server_default="pending",
    )
    exercise_sets_attempted_at = Column(DateTime, nullable=True)
    exercise_sets_error = Column(Text, nullable=True)

    created_at = Column(DateTime, nullable=False, default=utc_now)
    updated_at = Column(
        DateTime,
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    workout = relationship("Workout", back_populates="garmin_details")


class GarminActivitySet(Base):
    """
    Подход или период отдыха, полученный из Garmin Connect.

    Не смешивается с пользовательскими WorkoutExercise / ExerciseSet.
    """

    __tablename__ = "garmin_activity_sets"

    id = Column(Integer, primary_key=True, index=True)

    workout_id = Column(
        Integer,
        ForeignKey("workouts.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Порядковый индекс записи в Garmin exerciseSets.
    message_index = Column(Integer, nullable=False)

    set_type = Column(String(20), nullable=False)
    start_time = Column(DateTime, nullable=True)
    duration_seconds = Column(Float, nullable=True)

    repetition_count = Column(Integer, nullable=True)
    weight = Column(Float, nullable=True)
    weight_unit = Column(String(20), nullable=True)

    exercise_name = Column(String(255), nullable=True)
    exercise_category = Column(String(100), nullable=True)
    recognition_probability = Column(Float, nullable=True)

    raw_data = Column(JSON, nullable=True)

    created_at = Column(DateTime, nullable=False, default=utc_now)
    updated_at = Column(
        DateTime,
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    workout = relationship("Workout", back_populates="garmin_sets")

    __table_args__ = (
        UniqueConstraint(
            "workout_id",
            "message_index",
            name="uq_garmin_activity_sets_workout_message",
        ),
        Index(
            "ix_garmin_activity_sets_workout_id",
            "workout_id",
        ),
    )


class WorkoutMatch(Base):
    __tablename__ = "workout_matches"

    id = Column(Integer, primary_key=True, index=True)

    manual_workout_id = Column(
        Integer,
        ForeignKey("workouts.id"),
        nullable=False,
        unique=True,
    )
    source_workout_id = Column(
        Integer,
        ForeignKey("workouts.id"),
        nullable=False,
        unique=True,
    )

    status = Column(String(30), nullable=False, default="suggested")
    confidence = Column(Float, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utc_now)
    reviewed_at = Column(DateTime, nullable=True)

    manual_workout = relationship(
        "Workout",
        foreign_keys=[manual_workout_id],
    )
    source_workout = relationship(
        "Workout",
        foreign_keys=[source_workout_id],
    )

    __table_args__ = (
        CheckConstraint(
            "manual_workout_id != source_workout_id",
            name="ck_workout_match_different_records",
        ),
    )


# ============================================================
# 8. EXERCISE CATEGORIES
# ============================================================

class ExerciseCategory(Base):
    __tablename__ = "exercise_categories"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False, unique=True)
    description = Column(Text, nullable=True)

    exercises = relationship("Exercise", back_populates="category")
    
    __table_args__ = (
        CheckConstraint(
            "length(trim(name)) > 0",
            name="ck_exercise_categories_name_not_empty",
        ),
    )


# ============================================================
# 9. EXERCISES
# ============================================================

class Exercise(Base):
    __tablename__ = "exercises"

    id = Column(Integer, primary_key=True, index=True)
    category_id = Column(
        Integer,
        ForeignKey("exercise_categories.id"),
        nullable=True,
    )
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=True)

    name = Column(String(150), nullable=False)
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)

    category = relationship("ExerciseCategory", back_populates="exercises")
    workout_exercises = relationship(
        "WorkoutExercise",
        back_populates="exercise",
    )
    
    __table_args__ = (
        CheckConstraint(
            "length(trim(name)) > 0",
            name="ck_exercises_name_not_empty",
        ),
    )


# ============================================================
# 10. ENUMS FOR SEGMENTS & GROUPS
# ============================================================

class SegmentType(str, enum.Enum):
    warmup = "warmup"
    technical = "technical"
    rounds = "rounds"
    sparring = "sparring"
    strength = "strength"
    circuit = "circuit"
    cardio = "cardio"
    cooldown = "cooldown"
    recovery = "recovery"
    other = "other"


class GroupType(str, enum.Enum):
    superset = "superset"
    triset = "triset"
    circuit = "circuit"


class RepetitionType(str, enum.Enum):
    rounds = "rounds"
    techniques = "techniques"
    intervals = "intervals"
    sets = "sets"
    circuits = "circuits"


# ============================================================
# 11. WORKOUT SEGMENTS
# ============================================================

class WorkoutSegment(Base):
    __tablename__ = "workout_segments"

    id = Column(Integer, primary_key=True, index=True)
    workout_id = Column(Integer, ForeignKey("workouts.id", ondelete="CASCADE"), nullable=False)
    discipline_id = Column(Integer, nullable=True)  # Опциональный ID спортивного направления
    segment_type = Column(SQLEnum(SegmentType), nullable=False, default=SegmentType.other)
    name = Column(String(255), nullable=False)
    order_index = Column(Integer, default=0)
    duration_seconds = Column(Integer, nullable=True)
    notes = Column(Text, nullable=True)

    # Параметры быстрого ввода для раундов/интервалов
    repetition_type = Column(SQLEnum(RepetitionType), nullable=True)
    planned_count = Column(Integer, nullable=True)
    item_duration_seconds = Column(Integer, nullable=True)
    rest_seconds = Column(Integer, nullable=True)
    activity_mode = Column(String(100), nullable=True)

    # Связи
    workout = relationship("Workout", back_populates="segments")
    groups = relationship("WorkoutExerciseGroup", back_populates="segment", cascade="all, delete-orphan")
    exercises = relationship("WorkoutExercise", back_populates="segment", cascade="all, delete-orphan")


# ============================================================
# 12. WORKOUT EXERCISE GROUPS (Суперсеты, круги)
# ============================================================

class WorkoutExerciseGroup(Base):
    __tablename__ = "workout_exercise_groups"

    id = Column(Integer, primary_key=True, index=True)
    segment_id = Column(Integer, ForeignKey("workout_segments.id", ondelete="CASCADE"), nullable=False)
    group_type = Column(SQLEnum(GroupType), nullable=False)
    name = Column(String(255), nullable=True)
    rounds_count = Column(Integer, default=1)
    rest_seconds = Column(Integer, nullable=True)
    order_index = Column(Integer, default=0)

    segment = relationship("WorkoutSegment", back_populates="groups")
    exercises = relationship("WorkoutExercise", back_populates="group", cascade="all, delete-orphan")


# ============================================================
# 13. WORKOUT EXERCISES
# ============================================================

class WorkoutExercise(Base):
    __tablename__ = "workout_exercises"

    id = Column(Integer, primary_key=True, index=True)
    segment_id = Column(Integer, ForeignKey("workout_segments.id", ondelete="CASCADE"), nullable=False)
    group_id = Column(Integer, ForeignKey("workout_exercise_groups.id", ondelete="CASCADE"), nullable=True)
    exercise_id = Column(Integer, ForeignKey("exercises.id"), nullable=True)
    
    exercise_name = Column(String(150), nullable=False)
    order_index = Column(Integer, nullable=False, default=0)
    notes = Column(Text, nullable=True)

    segment = relationship("WorkoutSegment", back_populates="exercises")
    group = relationship("WorkoutExerciseGroup", back_populates="exercises")
    exercise = relationship("Exercise", back_populates="workout_exercises")
    sets = relationship(
        "ExerciseSet",
        back_populates="workout_exercise",
        cascade="all, delete-orphan",
    )
    
    __table_args__ = (
        Index(
            "ix_workout_exercises_workout_segment_order",
            "segment_id",
            "order_index",
        ),
        CheckConstraint(
            "order_index >= 0",
            name="ck_workout_exercises_order_non_negative",
        ),
        CheckConstraint(
            "length(trim(exercise_name)) > 0",
            name="ck_workout_exercises_name_not_empty",
        ),
    )


# ============================================================
# 14. EXERCISE SETS
# ============================================================

class ExerciseSet(Base):
    __tablename__ = "exercise_sets"

    id = Column(Integer, primary_key=True, index=True)
    workout_exercise_id = Column(
        Integer,
        ForeignKey("workout_exercises.id", ondelete="CASCADE"),
        nullable=False,
    )

    set_number = Column(Integer, nullable=True)
    round_number = Column(Integer, nullable=True)
    circuit_number = Column(Integer, nullable=True)

    repetitions = Column(Integer, nullable=True)
    weight_kg = Column(Numeric(8, 2), nullable=True)

    duration_seconds = Column(Integer, nullable=True)
    distance_meters = Column(Float, nullable=True)
    rest_seconds = Column(Integer, nullable=True)

    perceived_exertion = Column(Float, nullable=True)
    notes = Column(Text, nullable=True)

    workout_exercise = relationship("WorkoutExercise", back_populates="sets")
    
    __table_args__ = (
        CheckConstraint(
            "set_number IS NULL OR set_number > 0",
            name="ck_exercise_sets_set_number_positive",
        ),
        CheckConstraint(
            "round_number IS NULL OR round_number > 0",
            name="ck_exercise_sets_round_number_positive",
        ),
        CheckConstraint(
            "repetitions IS NULL OR repetitions >= 0",
            name="ck_exercise_sets_repetitions_non_negative",
        ),
        CheckConstraint(
            "weight_kg IS NULL OR weight_kg >= 0",
            name="ck_exercise_sets_weight_non_negative",
        ),
        CheckConstraint(
            "duration_seconds IS NULL OR duration_seconds >= 0",
            name="ck_exercise_sets_duration_non_negative",
        ),
        CheckConstraint(
            "distance_meters IS NULL OR distance_meters >= 0",
            name="ck_exercise_sets_distance_non_negative",
        ),
        CheckConstraint(
            "rest_seconds IS NULL OR rest_seconds >= 0",
            name="ck_exercise_sets_rest_non_negative",
        ),
        CheckConstraint(
            "perceived_exertion IS NULL OR "
            "(perceived_exertion >= 0 AND perceived_exertion <= 10)",
            name="ck_exercise_sets_rpe_range",
        ),
    )


# ============================================================
# 15. DAILY HEALTH SUMMARIES
# ============================================================

class DailyHealthSummary(Base):
    __tablename__ = "daily_health_summaries"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    source_id = Column(Integer, ForeignKey("data_sources.id"), nullable=False)

    metric_date = Column(Date, nullable=False)

    steps = Column(Integer, nullable=True)
    total_calories = Column(Float, nullable=True)
    active_calories = Column(Float, nullable=True)

    resting_heart_rate = Column(Float, nullable=True)
    average_heart_rate = Column(Float, nullable=True)
    minimum_heart_rate = Column(Float, nullable=True)
    maximum_heart_rate = Column(Float, nullable=True)

    average_stress_level = Column(Float, nullable=True)

    created_at = Column(DateTime, nullable=False, default=utc_now)
    updated_at = Column(
        DateTime,
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "source_id",
            "metric_date",
            name="uq_daily_health_user_source_date",
        ),
    )


# ============================================================
# 16. HEALTH MEASUREMENTS
# ============================================================

class HealthMeasurement(Base):
    __tablename__ = "health_measurements"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    source_id = Column(Integer, ForeignKey("data_sources.id"), nullable=False)

    metric_type = Column(String(100), nullable=False)

    value_numeric = Column(Float, nullable=True)
    value_text = Column(Text, nullable=True)
    unit = Column(String(50), nullable=True)

    measured_at = Column(DateTime, nullable=True)
    period_start = Column(DateTime, nullable=True)
    period_end = Column(DateTime, nullable=True)

    external_id = Column(String(255), nullable=True)
    created_at = Column(DateTime, nullable=False, default=utc_now)

    __table_args__ = (
        Index(
            "ix_health_measurements_user_type_time",
            "user_id",
            "metric_type",
            "measured_at",
        ),
    )


# ============================================================
# 17. SLEEP SESSIONS
# ============================================================

class SleepSession(Base):
    __tablename__ = "sleep_sessions"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    source_id = Column(Integer, ForeignKey("data_sources.id"), nullable=False)

    external_id = Column(String(255), nullable=True)

    started_at = Column(DateTime, nullable=False)
    ended_at = Column(DateTime, nullable=False)

    sleep_date = Column(Date, nullable=True)

    duration_seconds = Column(Integer, nullable=True)
    deep_sleep_seconds = Column(Integer, nullable=True)
    light_sleep_seconds = Column(Integer, nullable=True)
    rem_sleep_seconds = Column(Integer, nullable=True)
    awake_seconds = Column(Integer, nullable=True)

    sleep_score = Column(Float, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utc_now)

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "source_id",
            "sleep_date",
            name="uq_sleep_sessions_user_source_sleep_date",
        ),
        Index("ix_sleep_sessions_user_start", "user_id", "started_at"),
    )


# ============================================================
# 18. SOURCE PAYLOADS
# ============================================================

class SourcePayload(Base):
    __tablename__ = "source_payloads"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    source_id = Column(Integer, ForeignKey("data_sources.id"), nullable=False)

    payload_type = Column(String(100), nullable=False)
    external_id = Column(String(255), nullable=True)

    payload = Column(JSON, nullable=False)

    checksum = Column(String(128), nullable=True)
    received_at = Column(DateTime, nullable=False, default=utc_now)
    processed_at = Column(DateTime, nullable=True)
    processing_status = Column(
        String(30),
        nullable=False,
        default="pending",
    )

    __table_args__ = (
        Index(
            "ix_source_payloads_user_source_type",
            "user_id",
            "source_id",
            "payload_type",
        ),
    )