from datetime import date, datetime, timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from cryptography.fernet import Fernet

from app.api.user_credentials import router as user_credentials_router
from app.api.ai_coach import get_gemini_service, router as ai_coach_router
from app.api.auth import create_access_token, router as auth_router
from app.core.database import Base, get_db
from app.models.ai_coach import (
    CoachChatMessage,
    CoachConversation,
    AthleteObservation,
    AthleteProfile,
    CoachAnalysis,
)
from app.models.models import (
    GarminActivityDetails,
    GarminActivitySet,
    User,
    Workout,
)
from app.models.user_credentials import UserServiceCredential
from app.services.user_credentials import get_user_gemini_api_key
from app.services.user_credentials import CredentialConfigurationError


@pytest.fixture
def ai_coach_context(monkeypatch):
    monkeypatch.setenv(
        "GEMINI_CREDENTIALS_KEY",
        Fernet.generate_key().decode("ascii"),
    )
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
    db.add_all([
        AthleteProfile(
            owner_id=1,
            weight_kg=72,
            date_of_birth=date(1990, 5, 15),
        ),
        AthleteProfile(owner_id=2, weight_kg=99),
    ])
    db.commit()

    app = FastAPI()
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(ai_coach_router, prefix="/api/v1")
    app.include_router(user_credentials_router, prefix="/api/v1")

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as client:
        yield client, db, app

    db.close()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def authenticate(client, user_id=1, csrf_token="test-csrf-token"):
    client.cookies.set("access_token", create_access_token(user_id))
    client.cookies.set("csrf_token", csrf_token)
    return csrf_token


@pytest.mark.parametrize(
    ("method", "path", "kwargs"),
    [
        ("get", "/api/v1/ai-coach/profile?owner_id=2", {}),
        ("post", "/api/v1/ai-coach/profile?owner_id=2", {"json": {}}),
        (
            "post",
            "/api/v1/ai-coach/observations?owner_id=2&observation_text=test",
            {},
        ),
        ("post", "/api/v1/ai-coach/analyze?owner_id=2", {}),
        ("get", "/api/v1/ai-coach/chat/conversations", {}),
    ],
)
def test_ai_coach_routes_require_authentication(
    ai_coach_context,
    method,
    path,
    kwargs,
):
    client, _, _ = ai_coach_context

    response = getattr(client, method)(path, **kwargs)

    assert response.status_code == 401


@pytest.mark.parametrize(
    ("path", "kwargs"),
    [
        ("/api/v1/ai-coach/profile", {"json": {}}),
        ("/api/v1/ai-coach/observations?observation_text=test", {}),
        ("/api/v1/ai-coach/analyze", {}),
        ("/api/v1/ai-coach/chat/conversations", {"json": {}}),
    ],
)
def test_ai_coach_post_routes_require_csrf(ai_coach_context, path, kwargs):
    client, _, _ = ai_coach_context
    authenticate(client)

    response = client.post(path, **kwargs)

    assert response.status_code == 403


def test_profile_reads_and_updates_only_current_users_profile(ai_coach_context):
    client, db, _ = ai_coach_context
    csrf_token = authenticate(client)

    read_response = client.get("/api/v1/ai-coach/profile?owner_id=2")
    assert read_response.status_code == 200
    assert read_response.json()["owner_id"] == 1
    assert read_response.json()["weight_kg"] == 72

    update_response = client.post(
        "/api/v1/ai-coach/profile?owner_id=2",
        json={"weight_kg": 73},
        headers={"X-CSRF-Token": csrf_token},
    )

    assert update_response.status_code == 200
    assert update_response.json()["owner_id"] == 1
    assert update_response.json()["date_of_birth"] == "1990-05-15"
    assert db.query(AthleteProfile).filter_by(owner_id=1).one().weight_kg == 73
    assert db.query(AthleteProfile).filter_by(owner_id=2).one().weight_kg == 99



def test_profile_round_trips_dynamic_json_fields_without_data_loss(
    ai_coach_context,
):
    client, db, _ = ai_coach_context
    csrf_token = authenticate(client)

    payload = {
        "weight_kg": 61.5,
        "sports_experience": {
            "main_sport": "Бег",
            "custom_fields": [
                {
                    "id": "field_001",
                    "label": "Стаж",
                    "value": 5,
                    "type": "number",
                    "unit": "лет",
                }
            ],
            "legacy_sport_key": {"source": "legacy"},
        },
        "performance_metrics": {
            "custom_fields": [
                {
                    "id": "field_002",
                    "label": "VO2 max",
                    "value": 52,
                    "type": "number",
                    "unit": "мл/кг/мин",
                    "source_metadata": {"origin": "manual"},
                }
            ],
            "weight_history": [
                {
                    "id": "weight_001",
                    "date": "2026-11-20",
                    "value_kg": 62.0,
                    "source": "garmin",
                },
                {
                    "id": "weight_002",
                    "date": "2026-11-27",
                    "value_kg": 61.5,
                },
            ],
            "legacy_metric": {"preserve": True},
        },
        "training_goals": {
            "primary": "Выносливость",
            "custom_fields": [],
            "legacy_goal_key": ["old"],
        },
        "preferences": {
            "custom_fields": [],
            "unknown_preference": {"keep": True},
        },
        "schedule_constraints": {
            "custom_fields": [],
            "unknown_schedule_key": "preserve",
        },
        "recovery_profile": {
            "custom_fields": [],
            "unknown_recovery_key": 123,
        },
    }

    response = client.post(
        "/api/v1/ai-coach/profile",
        json=payload,
        headers={"X-CSRF-Token": csrf_token},
    )

    assert response.status_code == 200, response.text
    assert response.json()["weight_kg"] == 61.5

    read_response = client.get("/api/v1/ai-coach/profile")
    assert read_response.status_code == 200

    saved = read_response.json()

    for section in (
        "sports_experience",
        "performance_metrics",
        "training_goals",
        "preferences",
        "schedule_constraints",
        "recovery_profile",
    ):
        assert saved[section] == payload[section]

    assert saved["weight_kg"] == 61.5
    assert saved["owner_id"] == 1

    db.refresh(
        db.query(AthleteProfile).filter_by(owner_id=1).one()
    )
    profile = db.query(AthleteProfile).filter_by(owner_id=1).one()
    assert profile.weight_kg == 61.5
    assert profile.performance_metrics["legacy_metric"] == {"preserve": True}

def test_profile_saves_date_of_birth_returns_calculated_age_and_rejects_future(
    ai_coach_context,
):
    client, db, _ = ai_coach_context
    csrf_token = authenticate(client)

    response = client.post(
        "/api/v1/ai-coach/profile",
        json={"date_of_birth": "1990-05-15"},
        headers={"X-CSRF-Token": csrf_token},
    )

    assert response.status_code == 200
    assert response.json()["date_of_birth"] == "1990-05-15"
    assert response.json()["age"] is not None
    saved_date = (
        db.query(AthleteProfile)
        .filter_by(owner_id=1)
        .one()
        .date_of_birth
    )
    assert saved_date.isoformat() == "1990-05-15"

    future_date = (date.today() + timedelta(days=1)).isoformat()
    rejected = client.post(
        "/api/v1/ai-coach/profile",
        json={"date_of_birth": future_date},
        headers={"X-CSRF-Token": csrf_token},
    )

    assert rejected.status_code == 422


def test_observations_are_owned_by_current_user(ai_coach_context):
    client, db, _ = ai_coach_context
    csrf_token = authenticate(client)

    response = client.post(
        "/api/v1/ai-coach/observations"
        "?owner_id=2&observation_text=training%20note",
        headers={"X-CSRF-Token": csrf_token},
    )

    assert response.status_code == 200
    observation = db.query(AthleteObservation).one()
    assert observation.owner_id == 1
    assert observation.observation_text == "training note"


def test_analysis_uses_current_user_and_saves_under_same_owner(
    ai_coach_context,
    monkeypatch,
):
    client, db, app = ai_coach_context
    csrf_token = authenticate(client)
    received_owner_ids = []

    def assemble_context(self, owner_id):
        received_owner_ids.append(owner_id)
        return {
            "athlete_profile": {},
            "recent_observations": [
                {"observation": "actual context contract"}
            ],
            "recent_workouts": [],
            "sleep_history": [],
            "health_metrics": [],
        }

    class FakeGeminiService:
        def analyze_athlete(self, context):
            return {
                "analysis": {"overall_state": "Good"},
                "conclusions": {"summary": "Keep going"},
                "recommendations": {"immediate_actions": ["Rest"]},
            }

    monkeypatch.setattr(
        "app.api.ai_coach.ContextAssembler.assemble_context",
        assemble_context,
    )
    app.dependency_overrides[get_gemini_service] = lambda: FakeGeminiService()

    response = client.post(
        "/api/v1/ai-coach/analyze?owner_id=2",
        headers={"X-CSRF-Token": csrf_token},
    )

    assert response.status_code == 200
    assert received_owner_ids == [1]
    analysis = db.query(CoachAnalysis).one()
    assert analysis.owner_id == 1
    assert analysis.metrics_used["total_observations"] == 1


@pytest.mark.parametrize(
    ("language", "assessment", "conclusions"),
    [
        (
            "en",
            "Status: Training load analysis completed.",
            "Recommendations are based on the current data.",
        ),
        (
            "ru",
            "Состояние: Анализ тренировочной нагрузки завершен.",
            "Рекомендации сформированы на основе текущих данных.",
        ),
        (
            "uk",
            "Стан: Аналіз тренувального навантаження завершено.",
            "Рекомендації сформовано на основі поточних даних.",
        ),
    ],
)
def test_analysis_fallbacks_use_account_language(
    ai_coach_context, language, assessment, conclusions
):
    client, db, app = ai_coach_context
    user = db.query(User).filter_by(id=1).one()
    user.preferred_language = language
    db.commit()
    contexts = []

    class FakeGeminiService:
        def analyze_athlete(self, context):
            contexts.append(context)
            return {"analysis": {}, "conclusions": {}, "recommendations": {}}

    app.dependency_overrides[get_gemini_service] = lambda: FakeGeminiService()
    csrf_token = authenticate(client)
    response = client.post(
        "/api/v1/ai-coach/analyze",
        headers={"X-CSRF-Token": csrf_token},
    )

    assert response.status_code == 200
    assert contexts[0]["response_language"] == language
    assert response.json()["load_assessment"] == assessment
    assert response.json()["ai_conclusions"] == conclusions
    saved = db.query(CoachAnalysis).one()
    assert saved.load_assessment == assessment
    assert saved.ai_conclusions == conclusions


def test_analysis_preserves_conclusions_in_nested_lists(ai_coach_context):
    client, _, app = ai_coach_context

    class FakeGeminiService:
        def analyze_athlete(self, context):
            return {
                "analysis": {"overall_state": "Good"},
                "conclusions": {"items": ["Rest", {"detail": "Hydrate"}]},
                "recommendations": {},
            }

    app.dependency_overrides[get_gemini_service] = lambda: FakeGeminiService()
    csrf_token = authenticate(client)
    response = client.post(
        "/api/v1/ai-coach/analyze",
        headers={"X-CSRF-Token": csrf_token},
    )

    assert response.status_code == 200
    assert response.json()["load_assessment"] == "Status: Good"
    assert response.json()["ai_conclusions"] == "• Rest\n\n• Hydrate"


def test_gemini_errors_are_not_returned_to_client(ai_coach_context):
    client, _, app = ai_coach_context
    csrf_token = authenticate(client)

    class FailingGeminiService:
        def analyze_athlete(self, context):
            raise RuntimeError("private GEMINI_SECRET")

    app.dependency_overrides[get_gemini_service] = lambda: FailingGeminiService()

    response = client.post(
        "/api/v1/ai-coach/analyze",
        headers={"X-CSRF-Token": csrf_token},
    )

    assert response.status_code == 502
    assert response.json()["detail"] == (
        "Не удалось выполнить AI-анализ. Попробуйте позже."
    )
    assert "GEMINI_SECRET" not in response.text


def test_missing_user_gemini_key_has_clear_message_and_ignores_global_key(
    ai_coach_context,
    monkeypatch,
):
    client, _, _ = ai_coach_context
    csrf_token = authenticate(client)
    monkeypatch.setenv("GEMINI_API_KEY", "old-global-key")

    response = client.post(
        "/api/v1/ai-coach/analyze",
        headers={"X-CSRF-Token": csrf_token},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Сначала настройте Gemini API Key в разделе подключений."
    )
    assert "old-global-key" not in response.text


def test_personal_gemini_credentials_are_isolated_and_never_returned(
    ai_coach_context,
):
    client, db, _ = ai_coach_context
    csrf_token = authenticate(client, user_id=1)
    key_a = "personal-key-for-user-a"
    key_b = "personal-key-for-user-b"

    save_a = client.post(
        "/api/v1/user-credentials/gemini",
        json={"api_key": key_a},
        headers={"X-CSRF-Token": csrf_token},
    )
    assert save_a.status_code == 200
    assert key_a not in save_a.text

    replacement_key = "replacement-key-user-a"
    replace_a = client.post(
        "/api/v1/user-credentials/gemini",
        json={"api_key": replacement_key},
        headers={"X-CSRF-Token": csrf_token},
    )
    assert replace_a.status_code == 200
    assert replacement_key not in replace_a.text

    authenticate(client, user_id=2, csrf_token="csrf-user-b")
    save_b = client.post(
        "/api/v1/user-credentials/gemini",
        json={"api_key": key_b},
        headers={"X-CSRF-Token": "csrf-user-b"},
    )
    assert save_b.status_code == 200
    assert key_b not in save_b.text

    credentials = (
        db.query(UserServiceCredential)
        .order_by(UserServiceCredential.user_id)
        .all()
    )
    assert len(credentials) == 2
    assert replacement_key not in credentials[0].encrypted_secret
    assert key_b not in credentials[1].encrypted_secret
    assert get_user_gemini_api_key(db, 1) == replacement_key
    assert get_user_gemini_api_key(db, 2) == key_b

    status_a = client.get("/api/v1/user-credentials/gemini")
    assert status_a.json() == {"provider": "gemini", "configured": True}
    assert key_a not in status_a.text
    assert key_b not in status_a.text

    authenticate(client, user_id=1, csrf_token=csrf_token)
    delete_a = client.delete(
        "/api/v1/user-credentials/gemini",
        headers={"X-CSRF-Token": csrf_token},
    )
    assert delete_a.status_code == 200
    assert get_user_gemini_api_key(db, 2) == key_b
    assert db.query(UserServiceCredential).filter_by(user_id=1).first() is None


def test_gemini_analysis_uses_current_users_api_key(
    ai_coach_context,
    monkeypatch,
):
    client, db, _ = ai_coach_context
    first_key = "api-key-user-one"
    second_key = "api-key-user-two"
    monkeypatch.setenv("GEMINI_API_KEY", "global-key-must-not-be-used")

    from app.services.user_credentials import save_user_gemini_api_key

    save_user_gemini_api_key(db, 1, first_key)
    save_user_gemini_api_key(db, 2, second_key)
    initialized_keys = []

    class FakeGeminiService:
        def __init__(self, api_key):
            initialized_keys.append(api_key)

        def analyze_athlete(self, context):
            return {
                "analysis": {"overall_state": "Good"},
                "conclusions": {"summary": "Keep going"},
                "recommendations": {"immediate_actions": []},
            }

    monkeypatch.setattr(
        "app.api.ai_coach.GeminiCoachService",
        FakeGeminiService,
    )
    csrf_token = authenticate(client, user_id=1)
    response = client.post(
        "/api/v1/ai-coach/analyze",
        headers={"X-CSRF-Token": csrf_token},
    )

    assert response.status_code == 200
    assert initialized_keys == [first_key]


def test_corrupt_gemini_credential_fails_without_exposing_secret(ai_coach_context):
    _, db, _ = ai_coach_context
    db.add(UserServiceCredential(
        user_id=1,
        provider="gemini",
        encrypted_secret="not-a-valid-fernet-token",
    ))
    db.commit()

    with pytest.raises(CredentialConfigurationError) as error:
        get_user_gemini_api_key(db, 1)

    assert "not-a-valid-fernet-token" not in str(error.value)


def test_chat_conversations_are_private_and_writes_require_csrf(ai_coach_context):
    client, db, _ = ai_coach_context

    missing_csrf = client.post(
        "/api/v1/ai-coach/chat/conversations",
        json={},
    )
    assert missing_csrf.status_code == 401

    csrf_token = authenticate(client, user_id=1)
    created = client.post(
        "/api/v1/ai-coach/chat/conversations",
        json={},
        headers={"X-CSRF-Token": csrf_token},
    )
    assert created.status_code == 201
    conversation_id = created.json()["id"]
    assert db.query(CoachConversation).one().owner_id == 1

    authenticate(client, user_id=2, csrf_token="csrf-user-b")
    assert client.get(
        f"/api/v1/ai-coach/chat/conversations/{conversation_id}/messages"
    ).status_code == 404
    assert client.get(
        "/api/v1/ai-coach/chat/conversations"
    ).json() == []


def test_chat_saves_user_message_before_reporting_gemini_failure(
    ai_coach_context,
    monkeypatch,
):
    client, db, _ = ai_coach_context
    csrf_token = authenticate(client)
    conversation = CoachConversation(owner_id=1)
    db.add(conversation)
    db.commit()

    class FailingGeminiService:
        def respond_to_chat(self, context, history, message):
            raise RuntimeError("private provider response")

    monkeypatch.setattr(
        "app.api.ai_coach.get_gemini_service",
        lambda **kwargs: FailingGeminiService(),
    )

    response = client.post(
        f"/api/v1/ai-coach/chat/conversations/{conversation.id}/messages",
        json={"content": "Как скорректировать нагрузку?"},
        headers={"X-CSRF-Token": csrf_token},
    )

    assert response.status_code == 502
    assert "private provider response" not in response.text
    saved = db.query(CoachChatMessage).one()
    assert saved.role == "user"
    assert saved.content == "Как скорректировать нагрузку?"


def test_chat_saves_user_message_when_personal_gemini_key_is_missing(
    ai_coach_context,
):
    client, db, _ = ai_coach_context
    csrf_token = authenticate(client)
    conversation = CoachConversation(owner_id=1)
    db.add(conversation)
    db.commit()

    response = client.post(
        f"/api/v1/ai-coach/chat/conversations/{conversation.id}/messages",
        json={"content": "Сохраните мой вопрос до настройки Gemini."},
        headers={"X-CSRF-Token": csrf_token},
    )

    assert response.status_code == 400
    saved = db.query(CoachChatMessage).one()
    assert saved.content == "Сохраните мой вопрос до настройки Gemini."


def test_chat_sends_athlete_context_recent_history_and_relevant_memory(
    ai_coach_context,
    monkeypatch,
):
    client, db, _ = ai_coach_context
    csrf_token = authenticate(client)
    user = db.query(User).filter(User.id == 1).one()
    user.preferred_language = "uk"
    db.commit()
    conversation = CoachConversation(owner_id=1)
    other_conversation = CoachConversation(
        owner_id=1,
        title="Бег и восстановление",
        summary="Спортсмен готовится к беговому старту и бережёт колено.",
        summary_through_message_id=10,
    )
    db.add_all([conversation, other_conversation])
    db.commit()
    for role, content in (
        ("user", "Моя прошлая цель"),
        ("assistant", "Давайте отслеживать нагрузку."),
        ("user", "Я пробежал 5 км"),
        ("assistant", "Записал тренировку."),
    ):
        db.add(
            CoachChatMessage(
                conversation_id=conversation.id,
                role=role,
                content=content,
            )
        )
    db.commit()
    workout = Workout(
        owner_id=1,
        title="Garmin strength session",
        training_type="strength",
        external_id="garmin-activity-456",
        started_at=datetime.utcnow(),
        duration_seconds=1800,
    )
    db.add(workout)
    db.flush()
    db.add(
        GarminActivityDetails(
            workout_id=workout.id,
            aerobic_training_effect=3.1,
            hr_zone_4_seconds=240,
            summary_status="success",
            hr_zones_status="success",
            exercise_sets_status="success",
        )
    )
    db.add(
        GarminActivitySet(
            workout_id=workout.id,
            message_index=1,
            set_type="ACTIVE",
            duration_seconds=45,
            repetition_count=12,
            weight=50,
            weight_unit="kg",
            exercise_name="Bench press",
        )
    )
    db.commit()

    captured = {}

    class FakeGeminiService:
        def respond_to_chat(self, context, history, message):
            captured.update(context=context, history=history, message=message)
            return "Постепенно увеличивайте нагрузку."

    monkeypatch.setattr(
        "app.api.ai_coach.get_gemini_service",
        lambda **kwargs: FakeGeminiService(),
    )
    response = client.post(
        f"/api/v1/ai-coach/chat/conversations/{conversation.id}/messages",
        json={"content": "Как подготовиться к беговому старту?"},
        headers={"X-CSRF-Token": csrf_token},
    )

    assert response.status_code == 200, response.text
    assert captured["message"] == "Как подготовиться к беговому старту?"
    assert captured["context"]["response_language"] == "uk"
    assert [item["content"] for item in captured["history"]] == [
        "Моя прошлая цель",
        "Давайте отслеживать нагрузку.",
        "Я пробежал 5 км",
        "Записал тренировку.",
    ]
    assert captured["context"]["athlete_profile"]["weight_kg"] == 72
    garmin_workout = captured["context"]["recent_workouts"][0]
    assert garmin_workout["activity_id"] == "garmin-activity-456"
    assert garmin_workout["garmin_details"]["aerobic_training_effect"] == 3.1
    assert garmin_workout["garmin_details"]["hr_zone_4_seconds"] == 240
    assert garmin_workout["garmin_sets"][0]["repetition_count"] == 12
    assert garmin_workout["garmin_strength_summary"]["total_repetitions"] == 12
    assert captured["context"]["relevant_chat_memories"][0]["summary"] == (
        "Спортсмен готовится к беговому старту и бережёт колено."
    )
    assert db.query(CoachChatMessage).filter_by(
        conversation_id=conversation.id
    ).count() == 6
    assert db.query(CoachChatMessage).filter_by(
        conversation_id=conversation.id,
        role="assistant",
    ).order_by(CoachChatMessage.id.desc()).first().content == (
        "Постепенно увеличивайте нагрузку."
    )


def test_chat_history_is_bounded_and_old_messages_are_summarized(
    ai_coach_context,
    monkeypatch,
):
    client, db, _ = ai_coach_context
    csrf_token = authenticate(client)
    conversation = CoachConversation(owner_id=1)
    db.add(conversation)
    db.commit()
    for index in range(4):
        db.add(
            CoachChatMessage(
                conversation_id=conversation.id,
                role="user" if index % 2 == 0 else "assistant",
                content=f"Старое сообщение {index}",
            )
        )
    db.commit()

    from app.api import ai_coach

    monkeypatch.setattr(ai_coach, "CHAT_RECENT_MESSAGES", 2)
    monkeypatch.setattr(ai_coach, "CHAT_SUMMARY_BATCH_SIZE", 2)
    monkeypatch.setattr(ai_coach, "CHAT_SUMMARY_TRIGGER_SIZE", 3)
    monkeypatch.setattr(
        ai_coach,
        "CHAT_RETAINED_MESSAGES_PER_CONVERSATION",
        2,
    )
    captured = {}

    class FakeGeminiService:
        def respond_to_chat(self, context, history, message):
            captured["history"] = history
            return "Ответ тренера."

        def summarize_conversation(self, previous, messages):
            captured["summary_messages"] = messages
            return "Сохранённые цели спортсмена."

    monkeypatch.setattr(
        "app.api.ai_coach.get_gemini_service",
        lambda **kwargs: FakeGeminiService(),
    )
    response = client.post(
        f"/api/v1/ai-coach/chat/conversations/{conversation.id}/messages",
        json={"content": "Новое сообщение"},
        headers={"X-CSRF-Token": csrf_token},
    )

    assert response.status_code == 200, response.text
    assert [item["content"] for item in captured["history"]] == [
        "Старое сообщение 2",
        "Старое сообщение 3",
    ]
    assert [item["content"] for item in captured["summary_messages"]] == [
        "Старое сообщение 0",
        "Старое сообщение 1",
    ]
    db.refresh(conversation)
    assert conversation.summary == "Сохранённые цели спортсмена."
    assert conversation.summary_through_message_id == 2
    assert db.query(CoachChatMessage).filter_by(
        conversation_id=conversation.id
    ).count() == 6


def test_chat_retention_deletes_only_summarized_messages(
    ai_coach_context,
    monkeypatch,
):
    client, db, _ = ai_coach_context
    conversation = CoachConversation(
        owner_id=1,
        summary="Старые сведения сохранены.",
        summary_through_message_id=3,
    )
    db.add(conversation)
    db.commit()
    messages = [
        CoachChatMessage(
            conversation_id=conversation.id,
            role="user",
            content=f"Message {index}",
        )
        for index in range(6)
    ]
    db.add_all(messages)
    db.commit()

    from app.api import ai_coach

    monkeypatch.setattr(ai_coach, "CHAT_MAX_MESSAGES_PER_USER", 5)
    monkeypatch.setattr(
        ai_coach,
        "CHAT_RETAINED_MESSAGES_PER_CONVERSATION",
        2,
    )
    ai_coach._ensure_message_capacity(db, owner_id=1)

    retained = (
        db.query(CoachChatMessage)
        .filter_by(conversation_id=conversation.id)
        .order_by(CoachChatMessage.id)
        .all()
    )
    assert [message.content for message in retained] == [
        "Message 3",
        "Message 4",
        "Message 5",
    ]
    assert conversation.summary == "Старые сведения сохранены."


def test_chat_capacity_summarizes_old_history_before_cleanup(
    ai_coach_context,
    monkeypatch,
):
    client, db, _ = ai_coach_context
    csrf_token = authenticate(client)
    conversation = CoachConversation(owner_id=1)
    db.add(conversation)
    db.commit()
    db.add_all(
        CoachChatMessage(
            conversation_id=conversation.id,
            role="user" if index % 2 == 0 else "assistant",
            content=f"Историческое сообщение {index}",
        )
        for index in range(6)
    )
    db.commit()

    from app.api import ai_coach

    monkeypatch.setattr(ai_coach, "CHAT_MAX_MESSAGES_PER_USER", 5)
    monkeypatch.setattr(ai_coach, "CHAT_RECENT_MESSAGES", 2)
    monkeypatch.setattr(ai_coach, "CHAT_SUMMARY_BATCH_SIZE", 2)
    monkeypatch.setattr(ai_coach, "CHAT_SUMMARY_TRIGGER_SIZE", 3)
    monkeypatch.setattr(
        ai_coach,
        "CHAT_RETAINED_MESSAGES_PER_CONVERSATION",
        2,
    )
    summarized_batches = []

    class FakeGeminiService:
        def summarize_conversation(self, previous, messages):
            summarized_batches.append(messages)
            return f"Резюме {len(summarized_batches)}"

        def respond_to_chat(self, context, history, message):
            return "Ответ."

    monkeypatch.setattr(
        "app.api.ai_coach.get_gemini_service",
        lambda **kwargs: FakeGeminiService(),
    )
    response = client.post(
        f"/api/v1/ai-coach/chat/conversations/{conversation.id}/messages",
        json={"content": "Продолжим тренировочный план."},
        headers={"X-CSRF-Token": csrf_token},
    )

    assert response.status_code == 200, response.text
    assert len(summarized_batches) == 3
    assert db.query(CoachChatMessage).filter(
        CoachChatMessage.conversation_id == conversation.id
    ).count() == 4
    db.refresh(conversation)
    assert conversation.summary_through_message_id == 6


def test_chat_capacity_never_deletes_unsummarized_history(ai_coach_context, monkeypatch):
    client, db, _ = ai_coach_context
    csrf_token = authenticate(client)
    conversation = CoachConversation(owner_id=1)
    db.add(conversation)
    db.commit()
    db.add_all(
        CoachChatMessage(
            conversation_id=conversation.id,
            role="user" if index % 2 == 0 else "assistant",
            content=f"Несуммаризированное сообщение {index}",
        )
        for index in range(4)
    )
    db.commit()

    from app.api import ai_coach

    monkeypatch.setattr(ai_coach, "CHAT_MAX_MESSAGES_PER_USER", 5)
    monkeypatch.setattr(
        ai_coach,
        "CHAT_RETAINED_MESSAGES_PER_CONVERSATION",
        2,
    )
    response = client.post(
        f"/api/v1/ai-coach/chat/conversations/{conversation.id}/messages",
        json={"content": "Ещё одно сообщение"},
        headers={"X-CSRF-Token": csrf_token},
    )

    assert response.status_code == 507
    assert db.query(CoachChatMessage).filter_by(
        conversation_id=conversation.id
    ).count() == 4


def test_chat_conversation_delete_removes_only_owned_history(ai_coach_context):
    client, db, _ = ai_coach_context
    conversation = CoachConversation(owner_id=1)
    other_conversation = CoachConversation(owner_id=2)
    db.add_all([conversation, other_conversation])
    db.commit()
    db.add_all(
        [
            CoachChatMessage(
                conversation_id=conversation.id,
                role="user",
                content="Private history",
            ),
            CoachChatMessage(
                conversation_id=other_conversation.id,
                role="user",
                content="Other athlete history",
            ),
        ]
    )
    db.commit()

    csrf_token = authenticate(client, user_id=1)
    delete_url = f"/api/v1/ai-coach/chat/conversations/{conversation.id}"
    assert client.delete(delete_url).status_code == 403
    response = client.delete(
        delete_url,
        headers={"X-CSRF-Token": csrf_token},
    )

    assert response.status_code == 200
    assert response.json() == {"status": "deleted"}
    assert db.query(CoachConversation).filter_by(owner_id=1).count() == 0
    assert db.query(CoachChatMessage).filter_by(content="Private history").count() == 0
    assert (
        db.query(CoachChatMessage)
        .filter_by(content="Other athlete history")
        .one()
        .conversation.owner_id
        == 2
    )
