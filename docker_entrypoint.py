import os
import secrets
import subprocess
import sys
from pathlib import Path
from typing import Callable

from cryptography.fernet import Fernet

DATA_DIR = Path(os.getenv("APP_DATA_DIR", "/data"))


def _read_or_create_secret(
    name: str,
    filename: str,
    generate: Callable[[], str],
    validate: Callable[[str], None] | None = None,
) -> str:
    configured = os.getenv(name, "").strip()
    path = DATA_DIR / filename
    path.parent.mkdir(parents=True, exist_ok=True)

    if configured:
        if validate is not None:
            validate(configured)
        descriptor = os.open(
            path,
            os.O_WRONLY | os.O_CREAT | os.O_TRUNC,
            0o600,
        )
        with os.fdopen(descriptor, "w", encoding="ascii") as secret_file:
            secret_file.write(configured)
            secret_file.write("\n")
        os.chmod(path, 0o600)
        os.environ[name] = configured
        return configured

    try:
        value = generate()
        descriptor = os.open(
            path,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL,
            0o600,
        )
    except FileExistsError:
        value = path.read_text(encoding="ascii").strip()
        os.chmod(path, 0o600)
    else:
        with os.fdopen(descriptor, "w", encoding="ascii") as secret_file:
            secret_file.write(value)
            secret_file.write("\n")

    if not value:
        raise RuntimeError(f"Persisted {name} is empty: {path}")
    if validate is not None:
        validate(value)
    os.environ[name] = value
    return value


def initialize_secrets() -> None:
    _read_or_create_secret(
        "SECRET_KEY",
        ".secret_key",
        lambda: secrets.token_hex(32),
    )
    _read_or_create_secret(
        "GEMINI_CREDENTIALS_KEY",
        ".gemini_credentials_key",
        lambda: Fernet.generate_key().decode("ascii"),
        lambda value: Fernet(value.encode("ascii")),
    )
    _read_or_create_secret(
        "GARMIN_CREDENTIALS_KEY",
        ".garmin_credentials_key",
        lambda: Fernet.generate_key().decode("ascii"),
        lambda value: Fernet(value.encode("ascii")),
    )


def main() -> None:
    initialize_secrets()
    subprocess.run(["alembic", "upgrade", "head"], check=True)
    os.execvp(
        "uvicorn",
        [
            "uvicorn",
            "app.main:app",
            "--host",
            "0.0.0.0",
            "--port",
            os.getenv("PORT", "8000"),
        ],
    )


if __name__ == "__main__":
    main()
