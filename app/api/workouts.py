from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.auth import get_current_user, verify_csrf_token
from app.models.models import (
    DataSource,
    User,
    Workout as WorkoutModel,
    WorkoutMatch,
    WorkoutSegment,
    WorkoutExercise,
    ExerciseSet,
    RepetitionType,
    WorkoutExerciseGroup,
    Exercise as ExerciseModel,
)
from app.schemas.schemas import (
    Workout as WorkoutResponse,
    WorkoutCreate,
    WorkoutUpdate,
    WorkoutDetail,
    WorkoutSegmentCreate,
    WorkoutSegmentResponse,
    WorkoutExerciseGroupCreate,
    WorkoutExerciseGroupResponse,
    WorkoutExerciseCreate,
    WorkoutExerciseResponse,
)

# Создаем единый роутер с префиксом и тегами
router = APIRouter(prefix="/workouts", tags=["Workouts"])


# ============================================================
# HELPERS
# ============================================================


def get_owned_workout(
    db: Session,
    workout_id: int,
    owner_id: int,
) -> WorkoutModel:
    """Return a workout only if it belongs to the requested user."""
    workout = (
        db.query(WorkoutModel)
        .filter(
            WorkoutModel.id == workout_id,
            WorkoutModel.owner_id == owner_id,
        )
        .first()
    )

    if workout is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workout not found",
        )

    return workout


def get_or_create_manual_source(db: Session) -> DataSource:
    """Get or create the manual workout data source."""
    source = (
        db.query(DataSource)
        .filter(DataSource.code == "manual")
        .first()
    )

    if source is not None:
        if not source.is_active:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Manual data source is inactive",
            )
        return source

    source = DataSource(
        code="manual",
        name="Manual entry",
        description="Workouts entered manually by the user",
        is_active=True,
    )

    db.add(source)
    db.flush()

    return source


# ============================================================
# CREATE WORKOUT
# ============================================================

@router.post(
    "",
    response_model=WorkoutResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_workout(
    payload: WorkoutCreate,
    current_user: User = Depends(get_current_user),
    _: None = Depends(verify_csrf_token),
    db: Session = Depends(get_db),
):

    try:
        source = get_or_create_manual_source(db)

        workout_data = payload.model_dump(
            exclude={"owner_id"},
            exclude_unset=True,
        )

        workout = WorkoutModel(
            **workout_data,
            owner_id=current_user.id,
            source_id=source.id,
        )

        db.add(workout)
        db.commit()
        db.refresh(workout)

        return workout

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not create workout because of a database conflict",
        )


# ============================================================
# GET WORKOUT LIST
# ============================================================

@router.get(
    "",
    response_model=list[WorkoutResponse],
)
def get_workouts(
    current_user: User = Depends(get_current_user),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):

    workouts = (
        db.query(WorkoutModel)
        .filter(WorkoutModel.owner_id == current_user.id)
        .order_by(
            WorkoutModel.started_at.desc(),
            WorkoutModel.scheduled_time.desc(),
            WorkoutModel.id.desc(),
        )
        .offset(offset)
        .limit(limit)
        .all()
    )

    return workouts


# ============================================================
# GET SINGLE WORKOUT (WITH FULL HIERARCHY / DETAILS)
# ============================================================

@router.get(
    "/{workout_id}",
    response_model=WorkoutDetail,
)
def get_workout(
    workout_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):

    return get_owned_workout(
        db=db,
        workout_id=workout_id,
        owner_id=current_user.id,
    )


# ============================================================
# UPDATE WORKOUT
# ============================================================

@router.patch(
    "/{workout_id}",
    response_model=WorkoutResponse,
)
def update_workout(
    workout_id: int,
    payload: WorkoutUpdate,
    current_user: User = Depends(get_current_user),
    _: None = Depends(verify_csrf_token),
    db: Session = Depends(get_db),
):

    workout = get_owned_workout(
        db=db,
        workout_id=workout_id,
        owner_id=current_user.id,
    )

    changes = payload.model_dump(exclude_unset=True)

    if not changes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields provided for update",
        )

    if "title" in changes and changes["title"] is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Workout title cannot be null",
        )

    # Validate new timestamps against existing values.
    new_started_at = changes.get("started_at", workout.started_at)
    new_ended_at = changes.get("ended_at", workout.ended_at)

    if (
        new_started_at is not None
        and new_ended_at is not None
        and new_ended_at < new_started_at
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="ended_at cannot be earlier than started_at",
        )

    for field, value in changes.items():
        setattr(workout, field, value)

    try:
        db.commit()
        db.refresh(workout)
        return workout

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not update workout because of a database conflict",
        )


# ============================================================
# DELETE WORKOUT
# ============================================================

@router.delete(
    "/{workout_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_workout(
    workout_id: int,
    current_user: User = Depends(get_current_user),
    _: None = Depends(verify_csrf_token),
    db: Session = Depends(get_db),
):

    workout = get_owned_workout(
        db=db,
        workout_id=workout_id,
        owner_id=current_user.id,
    )

    match = (
        db.query(WorkoutMatch)
        .filter(
            or_(
                WorkoutMatch.manual_workout_id == workout_id,
                WorkoutMatch.source_workout_id == workout_id,
            )
        )
        .first()
    )

    if match is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Workout is linked to another workout. "
                "Remove or review the matching record first."
            ),
        )

    try:
        db.delete(workout)
        db.commit()
        return None

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Workout cannot be deleted because it is referenced "
                "by another database record"
            ),
        )


# ============================================================
# HELPERS FOR SEGMENTS AND EXERCISES
# ============================================================

def get_shared_exercise_or_404(
    db: Session,
    exercise_id: int | None,
) -> ExerciseModel | None:
    """Resolve only active exercises from the shared catalog."""
    if exercise_id is None:
        return None

    exercise = (
        db.query(ExerciseModel)
        .filter(
            ExerciseModel.id == exercise_id,
            ExerciseModel.owner_id.is_(None),
            ExerciseModel.is_active.is_(True),
        )
        .first()
    )

    if exercise is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active shared exercise not found",
        )

    return exercise


def build_exercise_sets(set_items) -> list[ExerciseSet]:
    return [
        ExerciseSet(**item.model_dump())
        for item in set_items
    ]


def resolve_exercise_name(
    exercise_data: WorkoutExerciseCreate,
    shared_exercise: ExerciseModel | None,
) -> str:
    if shared_exercise is not None:
        return shared_exercise.name

    name = exercise_data.exercise_name.strip()
    if not name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Exercise name cannot be empty",
        )

    return name


# ============================================================
# ADD SEGMENT TO WORKOUT (WITH FAST-ENTRY ROUNDS SUPPORT)
# ============================================================

@router.post(
    "/{workout_id}/segments",
    response_model=WorkoutSegmentResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_segment_to_workout(
    workout_id: int,
    segment_data: WorkoutSegmentCreate,
    current_user: User = Depends(get_current_user),
    _: None = Depends(verify_csrf_token),
    db: Session = Depends(get_db),
):
    workout = get_owned_workout(
        db=db,
        workout_id=workout_id,
        owner_id=current_user.id,
    )

    segment_name = segment_data.name.strip()
    if not segment_name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Segment name cannot be empty",
        )

    db_segment = WorkoutSegment(
        workout_id=workout.id,
        discipline_id=segment_data.discipline_id,
        segment_type=segment_data.segment_type,
        name=segment_name,
        order_index=segment_data.order_index,
        duration_seconds=segment_data.duration_seconds,
        notes=segment_data.notes,
        repetition_type=segment_data.repetition_type,
        planned_count=segment_data.planned_count,
        item_duration_seconds=segment_data.item_duration_seconds,
        rest_seconds=segment_data.rest_seconds,
        activity_mode=segment_data.activity_mode,
    )

    if (
        segment_data.planned_count
        and segment_data.repetition_type in (
            RepetitionType.rounds,
            RepetitionType.intervals,
            RepetitionType.techniques,
        )
    ):
        exercise_name = (
            f"{segment_name} "
            f"({segment_data.activity_mode or 'основная работа'})"
        )

        db_exercise = WorkoutExercise(
            exercise_name=exercise_name[:150],
            order_index=1,
            sets=[
                ExerciseSet(
                    round_number=i,
                    duration_seconds=segment_data.item_duration_seconds,
                    rest_seconds=segment_data.rest_seconds,
                )
                for i in range(1, segment_data.planned_count + 1)
            ],
        )
        db_segment.exercises.append(db_exercise)

    db.add(db_segment)

    try:
        db.commit()
        db.refresh(db_segment)
        return db_segment
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not create segment because of a database conflict",
        )


# ============================================================
# ADD EXERCISE GROUP (SUPERSETS / CIRCUITS) TO SEGMENT
# ============================================================

@router.post(
    "/segments/{segment_id}/groups",
    response_model=WorkoutExerciseGroupResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_group_to_segment(
    segment_id: int,
    group_data: WorkoutExerciseGroupCreate,
    current_user: User = Depends(get_current_user),
    _: None = Depends(verify_csrf_token),
    db: Session = Depends(get_db),
):
    segment = (
        db.query(WorkoutSegment)
        .filter(WorkoutSegment.id == segment_id)
        .first()
    )
    if segment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Segment not found",
        )

    get_owned_workout(
        db=db,
        workout_id=segment.workout_id,
        owner_id=current_user.id,
    )

    db_group = WorkoutExerciseGroup(
        segment_id=segment.id,
        group_type=group_data.group_type,
        name=group_data.name.strip() if group_data.name else None,
        rounds_count=group_data.rounds_count,
        rest_seconds=group_data.rest_seconds,
        order_index=group_data.order_index,
    )

    for ex_data in group_data.exercises:
        shared_exercise = get_shared_exercise_or_404(
            db,
            ex_data.exercise_id,
        )
        exercise_name = resolve_exercise_name(
            ex_data,
            shared_exercise,
        )

        db_exercise = WorkoutExercise(
            segment_id=segment.id,
            exercise_id=shared_exercise.id if shared_exercise else None,
            exercise_name=exercise_name,
            order_index=ex_data.order_index,
            notes=ex_data.notes,
            sets=build_exercise_sets(ex_data.sets),
        )
        db_group.exercises.append(db_exercise)

    db.add(db_group)

    try:
        db.commit()
        db.refresh(db_group)
        return db_group
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not create exercise group because of a database conflict",
        )


# ============================================================
# ADD INDEPENDENT EXERCISE TO SEGMENT
# ============================================================

@router.post(
    "/segments/{segment_id}/exercises",
    response_model=WorkoutExerciseResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_exercise_to_segment(
    segment_id: int,
    exercise_data: WorkoutExerciseCreate,
    current_user: User = Depends(get_current_user),
    _: None = Depends(verify_csrf_token),
    db: Session = Depends(get_db),
):
    segment = (
        db.query(WorkoutSegment)
        .filter(WorkoutSegment.id == segment_id)
        .first()
    )
    if segment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Segment not found",
        )

    get_owned_workout(
        db=db,
        workout_id=segment.workout_id,
        owner_id=current_user.id,
    )

    if exercise_data.group_id is not None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Use the group endpoint to add an exercise to a group",
        )

    shared_exercise = get_shared_exercise_or_404(
        db,
        exercise_data.exercise_id,
    )
    exercise_name = resolve_exercise_name(
        exercise_data,
        shared_exercise,
    )

    db_exercise = WorkoutExercise(
        segment_id=segment.id,
        group_id=None,
        exercise_id=shared_exercise.id if shared_exercise else None,
        exercise_name=exercise_name,
        order_index=exercise_data.order_index,
        notes=exercise_data.notes,
        sets=build_exercise_sets(exercise_data.sets),
    )

    db.add(db_exercise)

    try:
        db.commit()
        db.refresh(db_exercise)
        return db_exercise
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not create exercise because of a database conflict",
        )
