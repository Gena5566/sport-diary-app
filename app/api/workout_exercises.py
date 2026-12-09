from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.models.models import (
    User,
    Workout as WorkoutModel,
    Exercise as ExerciseModel,
    WorkoutExercise as WorkoutExerciseModel,
    ExerciseSet as ExerciseSetModel,
)
from app.schemas.schemas import (
    WorkoutDetail,
    WorkoutExerciseCreate,
    WorkoutExerciseUpdate,
    WorkoutExerciseResponse,
    ExerciseSetCreate,
    ExerciseSetUpdate,
    ExerciseSetResponse,
)


router = APIRouter()


# ============================================================
# HELPERS
# ============================================================

def check_owner(db: Session, owner_id: int) -> None:
    if db.get(User, owner_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )


def get_owned_workout(
    db: Session,
    workout_id: int,
    owner_id: int,
) -> WorkoutModel:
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


def get_owned_workout_exercise(
    db: Session,
    workout_exercise_id: int,
    owner_id: int,
) -> WorkoutExerciseModel:
    item = (
        db.query(WorkoutExerciseModel)
        .join(WorkoutModel)
        .filter(
            WorkoutExerciseModel.id == workout_exercise_id,
            WorkoutModel.owner_id == owner_id,
        )
        .first()
    )

    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workout exercise not found",
        )

    return item


def get_owned_exercise_set(
    db: Session,
    set_id: int,
    owner_id: int,
) -> ExerciseSetModel:
    item = (
        db.query(ExerciseSetModel)
        .join(WorkoutExerciseModel)
        .join(WorkoutModel)
        .filter(
            ExerciseSetModel.id == set_id,
            WorkoutModel.owner_id == owner_id,
        )
        .first()
    )

    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exercise set not found",
        )

    return item


def check_exercise_access(
    db: Session,
    exercise_id: int,
    owner_id: int,
) -> ExerciseModel:
    exercise = (
        db.query(ExerciseModel)
        .filter(
            ExerciseModel.id == exercise_id,
            (
                (ExerciseModel.owner_id == owner_id)
                | (ExerciseModel.owner_id.is_(None))
            ),
        )
        .first()
    )

    if exercise is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exercise not found or access denied",
        )

    return exercise


# ============================================================
# WORKOUT EXERCISES
# ============================================================

@router.post(
    "/workouts/{workout_id}/exercises",
    response_model=WorkoutExerciseResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_workout_exercise(
    workout_id: int,
    payload: WorkoutExerciseCreate,
    owner_id: int = Query(gt=0),
    db: Session = Depends(get_db),
):
    check_owner(db, owner_id)

    workout = get_owned_workout(db, workout_id, owner_id)

    exercise_name = payload.exercise_name.strip()

    if not exercise_name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Exercise name cannot be empty",
        )

    if payload.exercise_id is not None:
        check_exercise_access(db, payload.exercise_id, owner_id)

    try:
        workout_exercise = WorkoutExerciseModel(
            workout_id=workout.id,
            exercise_id=payload.exercise_id,
            exercise_name=exercise_name,
            order_index=payload.order_index,
            notes=payload.notes,
        )

        for set_payload in payload.sets:
            workout_exercise.sets.append(
                ExerciseSetModel(
                    **set_payload.model_dump()
                )
            )

        db.add(workout_exercise)
        db.commit()
        db.refresh(workout_exercise)

        return workout_exercise

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not create workout exercise",
        )


@router.get(
    "/workouts/{workout_id}/exercises",
    response_model=list[WorkoutExerciseResponse],
)
def get_workout_exercises(
    workout_id: int,
    owner_id: int = Query(gt=0),
    db: Session = Depends(get_db),
):
    check_owner(db, owner_id)
    get_owned_workout(db, workout_id, owner_id)

    return (
        db.query(WorkoutExerciseModel)
        .options(selectinload(WorkoutExerciseModel.sets))
        .filter(WorkoutExerciseModel.workout_id == workout_id)
        .order_by(
            WorkoutExerciseModel.order_index,
            WorkoutExerciseModel.id,
        )
        .all()
    )


@router.patch(
    "/workout-exercises/{workout_exercise_id}",
    response_model=WorkoutExerciseResponse,
)
def update_workout_exercise(
    workout_exercise_id: int,
    payload: WorkoutExerciseUpdate,
    owner_id: int = Query(gt=0),
    db: Session = Depends(get_db),
):
    check_owner(db, owner_id)

    item = get_owned_workout_exercise(
        db, workout_exercise_id, owner_id
    )

    changes = payload.model_dump(exclude_unset=True)

    if not changes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields provided for update",
        )

    if "exercise_id" in changes and changes["exercise_id"] is not None:
        check_exercise_access(db, changes["exercise_id"], owner_id)

    if "exercise_name" in changes:
        if changes["exercise_name"] is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Exercise name cannot be null",
            )

        changes["exercise_name"] = changes["exercise_name"].strip()

        if not changes["exercise_name"]:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Exercise name cannot be empty",
            )

    for field, value in changes.items():
        setattr(item, field, value)

    try:
        db.commit()
        db.refresh(item)
        return item

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not update workout exercise",
        )


@router.delete(
    "/workout-exercises/{workout_exercise_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_workout_exercise(
    workout_exercise_id: int,
    owner_id: int = Query(gt=0),
    db: Session = Depends(get_db),
):
    check_owner(db, owner_id)

    item = get_owned_workout_exercise(
        db, workout_exercise_id, owner_id
    )

    try:
        db.delete(item)
        db.commit()
        return None

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not delete workout exercise",
        )


# ============================================================
# EXERCISE SETS AND ROUNDS
# ============================================================

@router.post(
    "/workout-exercises/{workout_exercise_id}/sets",
    response_model=ExerciseSetResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_exercise_set(
    workout_exercise_id: int,
    payload: ExerciseSetCreate,
    owner_id: int = Query(gt=0),
    db: Session = Depends(get_db),
):
    check_owner(db, owner_id)

    item = get_owned_workout_exercise(
        db, workout_exercise_id, owner_id
    )

    exercise_set = ExerciseSetModel(
        workout_exercise_id=item.id,
        **payload.model_dump(),
    )

    try:
        db.add(exercise_set)
        db.commit()
        db.refresh(exercise_set)
        return exercise_set

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not create exercise set",
        )


@router.patch(
    "/exercise-sets/{set_id}",
    response_model=ExerciseSetResponse,
)
def update_exercise_set(
    set_id: int,
    payload: ExerciseSetUpdate,
    owner_id: int = Query(gt=0),
    db: Session = Depends(get_db),
):
    check_owner(db, owner_id)

    item = get_owned_exercise_set(db, set_id, owner_id)

    changes = payload.model_dump(exclude_unset=True)

    if not changes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields provided for update",
        )

    for field, value in changes.items():
        setattr(item, field, value)

    try:
        db.commit()
        db.refresh(item)
        return item

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not update exercise set",
        )


@router.delete(
    "/exercise-sets/{set_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_exercise_set(
    set_id: int,
    owner_id: int = Query(gt=0),
    db: Session = Depends(get_db),
):
    check_owner(db, owner_id)

    item = get_owned_exercise_set(db, set_id, owner_id)

    try:
        db.delete(item)
        db.commit()
        return None

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not delete exercise set",
        )


# ============================================================
# COMPLETE WORKOUT DETAILS
# ============================================================

@router.get(
    "/workouts/{workout_id}/details",
    response_model=WorkoutDetail,
)
def get_workout_details(
    workout_id: int,
    owner_id: int = Query(gt=0),
    db: Session = Depends(get_db),
):
    check_owner(db, owner_id)

    workout = (
        db.query(WorkoutModel)
        .options(
            selectinload(WorkoutModel.exercises)
            .selectinload(WorkoutExerciseModel.sets)
        )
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
