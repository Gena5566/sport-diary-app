import errno
import hashlib
import json
import os
import tempfile
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.orm import Session

from app.models.models import GarminConnection
from app.services.garmin_service import GarminService


class GarminCredentialsError(Exception):
    """Raised when a user's Garmin credentials cannot be loaded securely."""


def _garmin_token_root() -> Path:
    configured_root = os.getenv("GARMIN_TOKEN_DIR")
    if configured_root:
        return Path(configured_root).expanduser()

    data_directory = os.getenv("APP_DATA_DIR")
    if data_directory:
        return Path(data_directory).expanduser() / ".secrets" / "garmin"

    if os.getenv("VERCEL") == "1":
        return Path(tempfile.gettempdir()) / "sport-diary-garmin"

    project_root = Path(__file__).resolve().parents[2]
    return project_root / ".secrets" / "garmin"


def _cipher() -> Fernet:
    key = os.getenv("GARMIN_CREDENTIALS_KEY")
    if not key:
        raise GarminCredentialsError(
            "Garmin credential encryption is not configured."
        )

    try:
        return Fernet(key.encode("ascii"))
    except (ValueError, UnicodeEncodeError) as exc:
        raise GarminCredentialsError(
            "Garmin credential encryption is not configured correctly."
        ) from exc


def encrypt_garmin_credentials(email: str, password: str) -> str:
    payload = json.dumps({
        "email": email.strip().lower(),
        "password": password,
    }).encode("utf-8")
    return _cipher().encrypt(payload).decode("ascii")


def _decrypt_garmin_credentials(value: str) -> tuple[str, str]:
    try:
        payload = json.loads(_cipher().decrypt(value.encode("ascii")))
        email = payload["email"]
        password = payload["password"]
    except (InvalidToken, UnicodeEncodeError, ValueError, KeyError, TypeError) as exc:
        raise GarminCredentialsError(
            "Saved Garmin credentials are unavailable."
        ) from exc

    if not isinstance(email, str) or not isinstance(password, str):
        raise GarminCredentialsError(
            "Saved Garmin credentials are unavailable."
        )

    return email, password


def create_user_garmin_service(
    db: Session,
    user_id: int,
) -> GarminService:
    connection = (
        db.query(GarminConnection)
        .filter(GarminConnection.user_id == user_id)
        .first()
    )
    if connection is None or not connection.encrypted_credentials:
        raise GarminCredentialsError(
            "Garmin credentials have not been configured for this user."
        )

    email, password = _decrypt_garmin_credentials(
        connection.encrypted_credentials
    )
    account_key = hashlib.sha256(
        email.casefold().encode("utf-8")
    ).hexdigest()[:16]
    tokenstore = (
        _garmin_token_root()
        / f"user-{user_id}"
        / f"{account_key}.json"
    )

    return GarminService(
        email=email,
        password=password,
        tokenstore=tokenstore,
    )


def delete_user_garmin_tokens(user_id: int) -> None:
    token_root = _garmin_token_root()
    user_directory = token_root / f"user-{user_id}"

    if not user_directory.exists():
        return

    resolved_root = token_root.resolve()
    resolved_user_directory = user_directory.resolve()
    if (
        resolved_user_directory.parent != resolved_root
        or resolved_user_directory.name != f"user-{user_id}"
    ):
        raise GarminCredentialsError(
            "Garmin token storage is unavailable."
        )

    try:
        for token_file in resolved_user_directory.glob("*.json"):
            if token_file.is_file() or token_file.is_symlink():
                token_file.unlink()
        try:
            resolved_user_directory.rmdir()
        except OSError as exc:
            if exc.errno not in (errno.ENOTEMPTY, errno.EEXIST):
                raise
    except OSError as exc:
        raise GarminCredentialsError(
            "Garmin token storage could not be cleared."
        ) from exc
