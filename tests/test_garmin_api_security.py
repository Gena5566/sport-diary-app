import pytest
from cryptography.fernet import Fernet
from fastapi import FastAPI, HTTPException, Request
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.auth import (
    create_access_token,
    router as auth_router,
    verify_secure_transport,
)
from app.api.garmin import router as garmin_router
from app.core.database import Base, get_db
from app.models.models import GarminConnection, User, Workout
from app.services.garmin_credentials import encrypt_garmin_credentials
from app.services.garmin_credentials import (
    GarminCredentialsError,
    _cipher,
    _persist_user_garmin_tokens,
    _garmin_token_root,
    create_user_garmin_service,
    delete_user_garmin_tokens,
)


def test_garmin_tokens_use_persistent_data_directory(monkeypatch, tmp_path):
    monkeypatch.delenv("GARMIN_TOKEN_DIR", raising=False)
    monkeypatch.setenv("APP_DATA_DIR", str(tmp_path))

    assert _garmin_token_root() == tmp_path / ".secrets" / "garmin"


def test_garmin_token_directory_can_be_configured(monkeypatch, tmp_path):
    configured_directory = tmp_path / "garmin-tokens"
    monkeypatch.setenv("GARMIN_TOKEN_DIR", str(configured_directory))
    monkeypatch.setenv("APP_DATA_DIR", "/unused")

    assert _garmin_token_root() == configured_directory


@pytest.fixture
def garmin_api_context(monkeypatch):
    monkeypatch.setenv("GARMIN_CREDENTIALS_KEY", Fernet.generate_key().decode())
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    testing_session = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )
    db = testing_session()
    db.add_all([
        User(id=1, email="athlete@example.com", hashed_password="unused"),
        User(id=2, email="other@example.com", hashed_password="unused"),
    ])
    db.commit()

    app = FastAPI()
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(garmin_router, prefix="/api/v1")

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as client:
        yield client, db

    db.close()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def authenticate(client, user_id=1, csrf="garmin-csrf-token"):
    client.cookies.set("access_token", create_access_token(user_id))
    client.cookies.set("csrf_token", csrf)
    return csrf


@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/garmin/metrics?user_id=2",
        "/api/v1/garmin/activity/latest?user_id=2",
        "/api/v1/garmin/sync/status?user_id=2",
        "/api/v1/garmin/credentials",
        "/api/v1/garmin/auto-sync",
    ],
)
def test_garmin_get_routes_require_authentication(garmin_api_context, path):
    client, db = garmin_api_context

    response = client.get(path)

    assert response.status_code == 401


@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/garmin/sync?user_id=2",
        "/api/v1/garmin/sync/sleep?user_id=2",
        "/api/v1/garmin/credentials",
    ],
)
def test_garmin_post_routes_require_authentication(garmin_api_context, path):
    client, _ = garmin_api_context

    response = client.post(path, json={"email": "garmin@example.com", "password": "secret"})

    assert response.status_code == 401


def test_metrics_are_always_scoped_to_authenticated_user(
    garmin_api_context,
    monkeypatch,
):
    client, _ = garmin_api_context
    requested_user_ids = []

    def get_user_metrics(user_id, target_date=None):
        requested_user_ids.append(user_id)
        return {"user_id": user_id}

    monkeypatch.setattr(
        "app.api.garmin.garmin_metrics_service.get_user_metrics",
        get_user_metrics,
    )
    authenticate(client, user_id=1)

    response = client.get("/api/v1/garmin/metrics?user_id=2")

    assert response.status_code == 200
    assert response.json() == {"user_id": 1}
    assert requested_user_ids == [1]


def test_garmin_user_id_is_not_part_of_route_parameters(garmin_api_context):
    client, _ = garmin_api_context
    schemas = client.get("/openapi.json").json()["paths"]

    for path in (
        "/api/v1/garmin/metrics",
        "/api/v1/garmin/activity/latest",
        "/api/v1/garmin/sync",
        "/api/v1/garmin/sync/sleep",
        "/api/v1/garmin/sync/status",
        "/api/v1/garmin/auto-sync",
    ):
        for operation in schemas[path].values():
            assert all(
                parameter["name"] != "user_id"
                for parameter in operation.get("parameters", [])
            )


def test_activity_lookup_cannot_select_another_users_workout(garmin_api_context):
    client, db = garmin_api_context
    other_workout = Workout(
        owner_id=2,
        external_id="other-user-workout",
        title="Private workout",
        status="completed",
    )
    db.add(other_workout)
    db.commit()
    authenticate(client, user_id=1)

    response = client.get(
        f"/api/v1/garmin/activity/latest?user_id=2&workout_id={other_workout.id}"
    )

    assert response.status_code == 200
    assert response.json() == {"status": "empty", "activity": None}


@pytest.mark.parametrize(
    "path",
    ["/api/v1/garmin/sync", "/api/v1/garmin/sync/sleep"],
)
def test_garmin_sync_post_routes_require_csrf(garmin_api_context, path):
    client, _ = garmin_api_context
    authenticate(client)

    response = client.post(path)

    assert response.status_code == 403


def test_credential_save_requires_csrf(garmin_api_context):
    client, _ = garmin_api_context
    authenticate(client)

    response = client.post(
        "/api/v1/garmin/credentials",
        json={"email": "garmin@example.com", "password": "garmin-password"},
    )

    assert response.status_code == 403


def test_credential_delete_requires_csrf(garmin_api_context):
    client, _ = garmin_api_context
    authenticate(client)

    response = client.delete("/api/v1/garmin/credentials")

    assert response.status_code == 403


def test_auto_sync_settings_are_user_scoped_and_disabled_by_default(
    garmin_api_context,
):
    client, db = garmin_api_context
    db.add(GarminConnection(
        user_id=2,
        encrypted_credentials="other-user-secret",
        auto_sync_enabled=True,
        auto_sync_time_1="06:00",
        auto_sync_time_2="18:00",
    ))
    db.commit()
    authenticate(client, user_id=1)

    response = client.get("/api/v1/garmin/auto-sync")

    assert response.status_code == 200
    assert response.json() == {
        "enabled": False,
        "time_1": "07:00",
        "time_2": "22:00",
        "timezone": "Europe/Kyiv",
        "configured": False,
    }


def test_auto_sync_settings_require_csrf_and_garmin_credentials(
    garmin_api_context,
):
    client, _ = garmin_api_context
    authenticate(client)
    payload = {"enabled": True, "time_1": "07:00", "time_2": "22:00"}

    csrf_response = client.put("/api/v1/garmin/auto-sync", json=payload)
    assert csrf_response.status_code == 403

    response = client.put(
        "/api/v1/garmin/auto-sync",
        json=payload,
        headers={"X-CSRF-Token": "garmin-csrf-token"},
    )
    assert response.status_code == 409


def test_auto_sync_settings_validate_distinct_times_and_persist(
    garmin_api_context,
):
    client, db = garmin_api_context
    db.add(GarminConnection(
        user_id=1,
        encrypted_credentials="encrypted",
    ))
    db.commit()
    authenticate(client)

    duplicate_times = client.put(
        "/api/v1/garmin/auto-sync",
        json={"enabled": True, "time_1": "07:00", "time_2": "07:00"},
        headers={"X-CSRF-Token": "garmin-csrf-token"},
    )
    assert duplicate_times.status_code == 422

    response = client.put(
        "/api/v1/garmin/auto-sync",
        json={"enabled": True, "time_1": "06:45", "time_2": "21:15"},
        headers={"X-CSRF-Token": "garmin-csrf-token"},
    )
    assert response.status_code == 200
    assert response.json() == {
        "enabled": True,
        "time_1": "06:45",
        "time_2": "21:15",
        "timezone": "Europe/Kyiv",
    }
    saved = db.query(GarminConnection).filter_by(user_id=1).one()
    assert saved.auto_sync_enabled is True
    assert saved.last_auto_sync_slot is None


def test_auto_sync_rejects_malformed_time(garmin_api_context):
    client, _ = garmin_api_context
    authenticate(client)

    response = client.put(
        "/api/v1/garmin/auto-sync",
        json={"enabled": False, "time_1": "7:00", "time_2": "22:00"},
        headers={"X-CSRF-Token": "garmin-csrf-token"},
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    ("path", "target"),
    [
        ("/api/v1/garmin/sync?user_id=2", "submit_garmin_sync"),
        ("/api/v1/garmin/sync/sleep?user_id=2", "run_garmin_sleep_sync_with_session"),
    ],
)
def test_garmin_sync_targets_current_user_only(
    garmin_api_context,
    monkeypatch,
    path,
    target,
):
    client, db = garmin_api_context
    csrf = authenticate(client, user_id=1)
    received_ids = []

    if target == "submit_garmin_sync":
        db.add(GarminConnection(
            user_id=1,
            encrypted_credentials="encrypted",
        ))
        db.commit()

    def run_sync(user_id):
        received_ids.append(user_id)
        status = "queued" if target == "submit_garmin_sync" else "success"
        return {"status": status, "user_id": user_id}

    monkeypatch.setattr(f"app.api.garmin.{target}", run_sync)

    response = client.post(path, headers={"X-CSRF-Token": csrf})

    expected_status_code = 202 if target == "submit_garmin_sync" else 200
    assert response.status_code == expected_status_code
    assert response.json()["user_id"] == 1
    assert received_ids == [1]


def test_garmin_sync_requires_saved_credentials(garmin_api_context):
    client, _ = garmin_api_context
    csrf = authenticate(client, user_id=1)

    response = client.post(
        "/api/v1/garmin/sync",
        headers={"X-CSRF-Token": csrf},
    )

    assert response.status_code == 409
    assert "сохраните данные garmin" in response.json()["detail"].lower()


def test_garmin_sync_creates_persistent_job_on_vercel(
    garmin_api_context,
    monkeypatch,
):
    client, db = garmin_api_context
    csrf = authenticate(client, user_id=1)
    db.add(GarminConnection(
        user_id=1,
        encrypted_credentials=encrypt_garmin_credentials(
            "garmin@example.com",
            "garmin-password",
        ),
    ))
    db.commit()
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setattr(
        "app.api.garmin.create_garmin_sync_job",
        lambda db, user_id: {"job_id": 12, "status": "queued"},
    )

    response = client.post(
        "/api/v1/garmin/sync",
        headers={"X-CSRF-Token": csrf},
    )

    assert response.status_code == 202
    assert response.json() == {
        "job_id": 12,
        "status": "queued",
        "execution_mode": "browser_batches",
    }


def test_garmin_sync_step_is_user_scoped_and_csrf_protected(
    garmin_api_context,
    monkeypatch,
):
    client, _ = garmin_api_context
    csrf = authenticate(client, user_id=1)
    monkeypatch.setenv("VERCEL", "1")
    requested_user_ids = []
    monkeypatch.setattr(
        "app.api.garmin.process_garmin_sync_job",
        lambda db, user_id: requested_user_ids.append(user_id)
        or {"status": "running"},
    )

    response = client.post(
        "/api/v1/garmin/sync/step?user_id=2",
        headers={"X-CSRF-Token": csrf},
    )

    assert response.status_code == 200
    assert response.json() == {"status": "running"}
    assert requested_user_ids == [1]


def test_sync_status_is_authenticated_and_user_scoped(
    garmin_api_context,
    monkeypatch,
):
    client, _ = garmin_api_context
    requested_user_ids = []

    def get_status(user_id):
        requested_user_ids.append(user_id)
        return {"status": "idle", "user_id": user_id}

    monkeypatch.setattr("app.api.garmin.get_sync_status", get_status)
    authenticate(client, user_id=1)

    response = client.get("/api/v1/garmin/sync/status?user_id=2")

    assert response.status_code == 200
    assert response.json()["user_id"] == 1
    assert requested_user_ids == [1]


def test_credentials_are_encrypted_and_saved_for_current_user(
    garmin_api_context,
    monkeypatch,
):
    client, db = garmin_api_context
    monkeypatch.setattr(
        "app.api.garmin.delete_user_garmin_tokens",
        lambda user_id: None,
    )
    csrf = authenticate(client, user_id=1)

    response = client.post(
        "/api/v1/garmin/credentials",
        json={"email": "GARMIN@example.com", "password": "garmin-password"},
        headers={"X-CSRF-Token": csrf},
    )

    assert response.status_code == 200
    assert response.json() == {"status": "saved"}
    connection = db.query(GarminConnection).filter_by(user_id=1).one()
    assert "garmin-password" not in connection.encrypted_credentials
    assert "GARMIN@example.com" not in connection.encrypted_credentials
    assert db.query(GarminConnection).filter_by(user_id=2).first() is None


def test_credential_encryption_failure_preserves_existing_credentials(
    garmin_api_context,
    monkeypatch,
):
    client, db = garmin_api_context
    old_encrypted = encrypt_garmin_credentials(
        "old@example.com",
        "old-password",
    )
    db.add(GarminConnection(
        user_id=1,
        provider="garmin",
        encrypted_credentials=old_encrypted,
    ))
    db.commit()
    authenticate(client, user_id=1)
    cleanup_calls = []

    def fail_encryption(email, password):
        raise GarminCredentialsError("encryption unavailable")

    monkeypatch.setattr(
        "app.api.garmin.encrypt_garmin_credentials",
        fail_encryption,
    )
    monkeypatch.setattr(
        "app.api.garmin.delete_user_garmin_tokens",
        cleanup_calls.append,
    )

    response = client.post(
        "/api/v1/garmin/credentials",
        json={"email": "new@example.com", "password": "new-password"},
        headers={"X-CSRF-Token": "garmin-csrf-token"},
    )

    assert response.status_code == 503
    assert db.query(GarminConnection).filter_by(
        user_id=1
    ).one().encrypted_credentials == old_encrypted
    assert cleanup_calls == []


def test_token_cleanup_failure_preserves_existing_credentials(
    garmin_api_context,
    monkeypatch,
):
    client, db = garmin_api_context
    old_encrypted = encrypt_garmin_credentials(
        "old@example.com",
        "old-password",
    )
    db.add(GarminConnection(
        user_id=1,
        provider="garmin",
        encrypted_credentials=old_encrypted,
    ))
    db.commit()
    authenticate(client, user_id=1)

    def fail_cleanup(user_id):
        raise GarminCredentialsError("token cleanup unavailable")

    monkeypatch.setattr(
        "app.api.garmin.delete_user_garmin_tokens",
        fail_cleanup,
    )

    response = client.post(
        "/api/v1/garmin/credentials",
        json={"email": "new@example.com", "password": "new-password"},
        headers={"X-CSRF-Token": "garmin-csrf-token"},
    )

    assert response.status_code == 503
    assert db.query(GarminConnection).filter_by(
        user_id=1
    ).one().encrypted_credentials == old_encrypted


def test_credential_commit_failure_rolls_back_replacement(
    garmin_api_context,
    monkeypatch,
):
    client, db = garmin_api_context
    old_encrypted = encrypt_garmin_credentials(
        "old@example.com",
        "old-password",
    )
    db.add(GarminConnection(
        user_id=1,
        provider="garmin",
        encrypted_credentials=old_encrypted,
    ))
    db.commit()
    authenticate(client, user_id=1)
    cleanup_calls = []
    monkeypatch.setattr(
        "app.api.garmin.delete_user_garmin_tokens",
        cleanup_calls.append,
    )

    def fail_commit():
        raise SQLAlchemyError("database detail that must not reach the client")

    monkeypatch.setattr(db, "commit", fail_commit)
    response = client.post(
        "/api/v1/garmin/credentials",
        json={"email": "new@example.com", "password": "new-password"},
        headers={"X-CSRF-Token": "garmin-csrf-token"},
    )

    assert response.status_code == 503
    assert "database detail" not in response.text
    assert cleanup_calls == [1]
    monkeypatch.undo()
    assert db.query(GarminConnection).filter_by(
        user_id=1
    ).one().encrypted_credentials == old_encrypted


def test_garmin_credential_status_and_delete_are_user_scoped(
    garmin_api_context,
    monkeypatch,
):
    client, db = garmin_api_context
    monkeypatch.setattr(
        "app.api.garmin.delete_user_garmin_tokens",
        lambda user_id: None,
    )
    db.add_all([
        GarminConnection(
            user_id=1,
            provider="garmin",
            encrypted_credentials=encrypt_garmin_credentials(
                "one@example.com",
                "one-private-password",
            ),
            auto_sync_enabled=True,
        ),
        GarminConnection(
            user_id=2,
            provider="garmin",
            encrypted_credentials=encrypt_garmin_credentials(
                "two@example.com",
                "two-private-password",
            ),
        ),
    ])
    db.commit()
    csrf = authenticate(client, user_id=1)

    status = client.get("/api/v1/garmin/credentials")
    assert status.status_code == 200
    assert status.json() == {
        "provider": "garmin",
        "configured": True,
        "status": "disconnected",
    }
    assert "one@example.com" not in status.text
    assert "one-private-password" not in status.text
    assert "two@example.com" not in status.text

    deleted = client.delete(
        "/api/v1/garmin/credentials",
        headers={"X-CSRF-Token": csrf},
    )
    assert deleted.status_code == 200
    assert deleted.json() == {"provider": "garmin", "configured": False}
    assert db.query(GarminConnection).filter_by(user_id=1).one().encrypted_credentials is None
    assert db.query(GarminConnection).filter_by(user_id=1).one().encrypted_tokens is None
    assert db.query(GarminConnection).filter_by(user_id=1).one().auto_sync_enabled is False
    assert db.query(GarminConnection).filter_by(user_id=2).one().encrypted_credentials


def test_garmin_token_cleanup_is_scoped_to_one_user(tmp_path, monkeypatch):
    root = tmp_path / "garmin"
    user_one = root / "user-1"
    user_two = root / "user-2"
    user_one.mkdir(parents=True)
    user_two.mkdir()
    (user_one / "tokens.json").write_text("private token")
    (user_one / "keep.txt").write_text("unrelated file")
    (user_two / "tokens.json").write_text("other user's token")
    monkeypatch.setattr(
        "app.services.garmin_credentials._garmin_token_root",
        lambda: root,
    )

    delete_user_garmin_tokens(1)

    assert not (user_one / "tokens.json").exists()
    assert (user_one / "keep.txt").exists()
    assert (user_two / "tokens.json").exists()


def test_garmin_tokens_are_encrypted_in_database_and_restored(
    garmin_api_context,
    monkeypatch,
    tmp_path,
):
    _, db = garmin_api_context
    connection = GarminConnection(
        user_id=1,
        provider="garmin",
        encrypted_credentials=encrypt_garmin_credentials(
            "athlete@example.test",
            "garmin-password",
        ),
    )
    db.add(connection)
    db.commit()
    monkeypatch.setattr(
        "app.services.garmin_credentials._garmin_token_root",
        lambda: tmp_path,
    )
    token_file = tmp_path / "source.json"
    token_payload = b'{"oauth1":"private-token","oauth2":"private-token"}'
    token_file.write_bytes(token_payload)

    _persist_user_garmin_tokens(db, 1, token_file)

    db.refresh(connection)
    assert connection.encrypted_tokens != token_payload.decode()
    assert _cipher().decrypt(connection.encrypted_tokens.encode()) == token_payload

    service = create_user_garmin_service(db, 1)
    restored_file = service.tokenstore_path
    assert restored_file is not None
    assert restored_file.read_bytes() == token_payload
    assert restored_file.stat().st_mode & 0o777 == 0o600


def test_secure_transport_rejects_remote_http():
    request = Request({
        "type": "http",
        "scheme": "http",
        "server": ("app.example.test", 80),
        "client": ("192.0.2.1", 12345),
        "method": "POST",
        "path": "/api/v1/garmin/credentials",
        "query_string": b"",
        "headers": [(b"host", b"app.example.test")],
    })

    with pytest.raises(HTTPException) as error:
        verify_secure_transport(request)

    assert error.value.status_code == 400
    assert "HTTPS" in error.value.detail


def test_user_garmin_services_receive_isolated_tokens(
    garmin_api_context,
    monkeypatch,
):
    _, db = garmin_api_context
    db.add_all([
        GarminConnection(
            user_id=1,
            provider="garmin",
            encrypted_credentials=encrypt_garmin_credentials(
                "one@example.com",
                "first-password",
            ),
        ),
        GarminConnection(
            user_id=2,
            provider="garmin",
            encrypted_credentials=encrypt_garmin_credentials(
                "two@example.com",
                "second-password",
            ),
        ),
    ])
    db.commit()
    created = []

    def fake_garmin_service(**kwargs):
        created.append(kwargs)
        return object()

    monkeypatch.setattr(
        "app.services.garmin_credentials.GarminService",
        fake_garmin_service,
    )

    create_user_garmin_service(db, 1)
    create_user_garmin_service(db, 2)

    assert created[0]["email"] == "one@example.com"
    assert created[1]["email"] == "two@example.com"
    assert created[0]["tokenstore"] != created[1]["tokenstore"]
    assert "user-1" in str(created[0]["tokenstore"])
    assert "user-2" in str(created[1]["tokenstore"])


def test_global_garmin_environment_credentials_are_not_used(
    garmin_api_context,
    monkeypatch,
):
    _, db = garmin_api_context
    monkeypatch.setenv("GARMIN_EMAIL", "shared@example.com")
    monkeypatch.setenv("GARMIN_PASSWORD", "shared-password")

    with pytest.raises(GarminCredentialsError):
        create_user_garmin_service(db, user_id=1)
