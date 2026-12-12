from pathlib import Path

from app.services import garmin_service


def test_login_persists_tokens_after_garmin_refresh(monkeypatch, tmp_path):
    token_file = tmp_path / "garmin_tokens.json"
    refreshed_tokens = b'{"oauth2":"refreshed-token"}'
    persisted = []

    class FakeGarmin:
        def __init__(self, email, password):
            assert email == "athlete@example.test"
            assert password == "garmin-password"

        def login(self, tokenstore):
            assert tokenstore == str(token_file)
            token_file.write_bytes(refreshed_tokens)

    monkeypatch.setattr(garmin_service, "Garmin", FakeGarmin)

    service = garmin_service.GarminService(
        email="athlete@example.test",
        password="garmin-password",
        tokenstore=token_file,
        token_save_callback=lambda: persisted.append(
            token_file.read_bytes()
        ),
    )

    assert service.login() is True
    assert persisted == [refreshed_tokens]
    assert Path(token_file).stat().st_mode & 0o777 == 0o600


def test_login_does_not_persist_tokens_before_garmin_login(
    monkeypatch,
    tmp_path,
):
    token_file = tmp_path / "garmin_tokens.json"
    token_file.write_bytes(b'{"oauth2":"old-token"}')
    persisted = []

    class FakeGarmin:
        def __init__(self, email, password):
            pass

        def login(self, tokenstore):
            token_file.write_bytes(b'{"oauth2":"new-token"}')

    monkeypatch.setattr(garmin_service, "Garmin", FakeGarmin)

    service = garmin_service.GarminService(
        email="athlete@example.test",
        password="garmin-password",
        tokenstore=token_file,
        token_save_callback=lambda: persisted.append(
            token_file.read_bytes()
        ),
    )

    assert service.login() is True
    assert persisted == [b'{"oauth2":"new-token"}']
