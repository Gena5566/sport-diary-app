import os

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.orm import Session

from app.models.user_credentials import UserServiceCredential
from app.models.models import utc_now

GEMINI_PROVIDER = "gemini"


class CredentialConfigurationError(Exception):
    """Credential encryption or stored secret configuration is invalid."""


class CredentialNotConfiguredError(Exception):
    """The user has not configured credentials for a provider."""


def _cipher() -> Fernet:
    key = os.getenv("GEMINI_CREDENTIALS_KEY")
    if not key:
        raise CredentialConfigurationError(
            "Gemini credential encryption key is not configured."
        )

    try:
        return Fernet(key.encode("ascii"))
    except (ValueError, UnicodeEncodeError) as exc:
        raise CredentialConfigurationError(
            "Gemini credential encryption key is invalid."
        ) from exc


def save_user_gemini_api_key(
    db: Session,
    user_id: int,
    api_key: str,
) -> None:
    secret = api_key.strip()
    if not secret:
        raise ValueError("Gemini API key must not be empty.")

    encrypted_secret = _cipher().encrypt(secret.encode("utf-8")).decode("ascii")
    credential = (
        db.query(UserServiceCredential)
        .filter(
            UserServiceCredential.user_id == user_id,
            UserServiceCredential.provider == GEMINI_PROVIDER,
        )
        .first()
    )

    if credential is None:
        credential = UserServiceCredential(
            user_id=user_id,
            provider=GEMINI_PROVIDER,
            encrypted_secret=encrypted_secret,
        )
        db.add(credential)
    else:
        credential.encrypted_secret = encrypted_secret
        credential.updated_at = utc_now()

    db.commit()


def get_user_gemini_api_key(db: Session, user_id: int) -> str:
    credential = (
        db.query(UserServiceCredential)
        .filter(
            UserServiceCredential.user_id == user_id,
            UserServiceCredential.provider == GEMINI_PROVIDER,
        )
        .first()
    )
    if credential is None:
        raise CredentialNotConfiguredError(
            "Gemini credentials are not configured for this user."
        )

    try:
        return _cipher().decrypt(
            credential.encrypted_secret.encode("ascii")
        ).decode("utf-8")
    except (InvalidToken, UnicodeEncodeError, UnicodeDecodeError) as exc:
        raise CredentialConfigurationError(
            "Stored Gemini credentials cannot be decrypted."
        ) from exc


def has_user_gemini_api_key(db: Session, user_id: int) -> bool:
    return (
        db.query(UserServiceCredential.id)
        .filter(
            UserServiceCredential.user_id == user_id,
            UserServiceCredential.provider == GEMINI_PROVIDER,
        )
        .first()
        is not None
    )


def delete_user_gemini_api_key(db: Session, user_id: int) -> bool:
    credential = (
        db.query(UserServiceCredential)
        .filter(
            UserServiceCredential.user_id == user_id,
            UserServiceCredential.provider == GEMINI_PROVIDER,
        )
        .first()
    )
    if credential is None:
        return False

    db.delete(credential)
    db.commit()
    return True
