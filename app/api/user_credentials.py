import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.auth import (
    get_current_user,
    verify_csrf_token,
    verify_secure_transport,
)
from app.core.database import get_db
from app.models.models import User
from app.services.user_credentials import (
    CredentialConfigurationError,
    delete_user_gemini_api_key,
    has_user_gemini_api_key,
    save_user_gemini_api_key,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/user-credentials", tags=["user-credentials"])


class GeminiCredentialRequest(BaseModel):
    api_key: str = Field(min_length=1, max_length=4096)


@router.get("/gemini")
def get_gemini_credential_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return {
        "provider": "gemini",
        "configured": has_user_gemini_api_key(db, current_user.id),
    }


@router.post("/gemini")
def save_gemini_credential(
    payload: GeminiCredentialRequest,
    current_user: User = Depends(get_current_user),
    _: None = Depends(verify_csrf_token),
    __: None = Depends(verify_secure_transport),
    db: Session = Depends(get_db),
):
    try:
        save_user_gemini_api_key(db, current_user.id, payload.api_key)
    except CredentialConfigurationError as exc:
        logger.error(
            "Gemini credential storage unavailable for user_id=%s (%s)",
            current_user.id,
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=503,
            detail="Защищённое хранилище Gemini временно недоступно.",
        ) from None

    return {"provider": "gemini", "configured": True}


@router.delete("/gemini")
def delete_gemini_credential(
    current_user: User = Depends(get_current_user),
    _: None = Depends(verify_csrf_token),
    __: None = Depends(verify_secure_transport),
    db: Session = Depends(get_db),
):
    delete_user_gemini_api_key(db, current_user.id)
    return {"provider": "gemini", "configured": False}
