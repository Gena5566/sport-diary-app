import os

from cryptography.fernet import Fernet

import docker_entrypoint


def test_missing_secrets_are_generated_and_reused_from_data_volume(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(docker_entrypoint, "DATA_DIR", tmp_path)
    for name in (
        "SECRET_KEY",
        "GEMINI_CREDENTIALS_KEY",
        "GARMIN_CREDENTIALS_KEY",
    ):
        monkeypatch.delenv(name, raising=False)

    docker_entrypoint.initialize_secrets()
    first_values = {
        name: os.environ[name]
        for name in (
            "SECRET_KEY",
            "GEMINI_CREDENTIALS_KEY",
            "GARMIN_CREDENTIALS_KEY",
        )
    }

    Fernet(first_values["GEMINI_CREDENTIALS_KEY"].encode("ascii"))
    Fernet(first_values["GARMIN_CREDENTIALS_KEY"].encode("ascii"))
    for filename in (
        ".secret_key",
        ".gemini_credentials_key",
        ".garmin_credentials_key",
    ):
        assert (tmp_path / filename).stat().st_mode & 0o777 == 0o600

    for name in first_values:
        monkeypatch.delenv(name)
    docker_entrypoint.initialize_secrets()

    assert {
        name: os.environ[name]
        for name in first_values
    } == first_values


def test_configured_secrets_are_validated_and_persisted(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(docker_entrypoint, "DATA_DIR", tmp_path)
    configured_secret = Fernet.generate_key().decode("ascii")
    monkeypatch.setenv("GEMINI_CREDENTIALS_KEY", configured_secret)

    docker_entrypoint.initialize_secrets()

    assert (tmp_path / ".gemini_credentials_key").read_text().strip() == (
        configured_secret
    )
    assert (tmp_path / ".gemini_credentials_key").stat().st_mode & 0o777 == (
        0o600
    )
