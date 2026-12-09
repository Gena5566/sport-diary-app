from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.auth import get_current_user, verify_csrf_token
from app.models.models import (
    Exercise as ExerciseModel,
    ExerciseCategory as ExerciseCategoryModel,
    User,
)
from app.schemas.schemas import (
    ExerciseCategoryResponse,
    ExerciseResponse,
)


router = APIRouter()


CATALOG_READ_ONLY_MESSAGE = (
    "Shared exercise catalog is read-only until administrator "
    "permissions are configured."
)


# ============================================================
# HELPERS
# ============================================================

def require_catalog_write_disabled(
    current_user: User = Depends(get_current_user),
    _: None = Depends(verify_csrf_token),
) -> None:
    """
    Require authentication and CSRF protection.
    Regular users cannot modify the shared catalog yet.
    """
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=CATALOG_READ_ONLY_MESSAGE,
    )


def get_category_or_404(
    db: Session,
    category_id: int,
) -> ExerciseCategoryModel:
    category = db.get(ExerciseCategoryModel, category_id)

    if category is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Exercise category not found",
        )

    return category


def get_shared_active_exercise_or_404(
    db: Session,
    exercise_id: int,
) -> ExerciseModel:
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
            detail="Exercise not found",
        )

    return exercise


# ============================================================
# EXERCISE CATEGORIES
# ============================================================

@router.post(
    "/exercise-categories",
    status_code=status.HTTP_403_FORBIDDEN,
    dependencies=[Depends(require_catalog_write_disabled)],
)
def create_exercise_category():
    pass


@router.get(
    "/exercise-categories",
    response_model=list[ExerciseCategoryResponse],
)
def get_exercise_categories(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return (
        db.query(ExerciseCategoryModel)
        .order_by(ExerciseCategoryModel.name.asc())
        .all()
    )


@router.get(
    "/exercise-categories/{category_id}",
    response_model=ExerciseCategoryResponse,
)
def get_exercise_category(
    category_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_category_or_404(db, category_id)


@router.patch(
    "/exercise-categories/{category_id}",
    status_code=status.HTTP_403_FORBIDDEN,
    dependencies=[Depends(require_catalog_write_disabled)],
)
def update_exercise_category(category_id: int):
    pass


@router.delete(
    "/exercise-categories/{category_id}",
    status_code=status.HTTP_403_FORBIDDEN,
    dependencies=[Depends(require_catalog_write_disabled)],
)
def delete_exercise_category(category_id: int):
    pass


# ============================================================
# EXERCISES
# ============================================================

@router.post(
    "/exercises",
    status_code=status.HTTP_403_FORBIDDEN,
    dependencies=[Depends(require_catalog_write_disabled)],
)
def create_exercise():
    pass


@router.get(
    "/exercises",
    response_model=list[ExerciseResponse],
)
def get_exercises(
    category_id: int | None = Query(default=None, gt=0),
    active_only: bool = True,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(ExerciseModel).filter(
        ExerciseModel.owner_id.is_(None)
    )

    if category_id is not None:
        query = query.filter(
            ExerciseModel.category_id == category_id
        )

    if active_only:
        query = query.filter(
            ExerciseModel.is_active.is_(True)
        )

    return (
        query
        .order_by(ExerciseModel.name.asc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.get(
    "/exercises/{exercise_id}",
    response_model=ExerciseResponse,
)
def get_exercise(
    exercise_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_shared_active_exercise_or_404(db, exercise_id)


@router.patch(
    "/exercises/{exercise_id}",
    status_code=status.HTTP_403_FORBIDDEN,
    dependencies=[Depends(require_catalog_write_disabled)],
)
def update_exercise(exercise_id: int):
    pass


@router.delete(
    "/exercises/{exercise_id}",
    status_code=status.HTTP_403_FORBIDDEN,
    dependencies=[Depends(require_catalog_write_disabled)],
)
def delete_exercise(exercise_id: int):
    pass
