import pytest

from app.services import gemini_coach
from app.services.gemini_coach import GeminiCoachService, GeminiResponseError


def test_gemini_service_requires_explicit_api_key(monkeypatch):
    captured = {}

    class FakeClient:
        def __init__(self, **kwargs):
            captured.update(kwargs)

    monkeypatch.setattr(gemini_coach.genai, "Client", FakeClient)
    monkeypatch.setenv("GEMINI_API_KEY", "do-not-use-global-key")

    GeminiCoachService(api_key="per-user-key")

    assert captured["api_key"] == "per-user-key"


def test_gemini_parse_error_does_not_include_model_response():
    model_response = "private athlete data accidentally echoed by model"
    service = object.__new__(GeminiCoachService)

    class FakeModels:
        def generate_content(self, **kwargs):
            return type("Response", (), {"text": model_response})()

    service.client = type(
        "Client",
        (),
        {"models": FakeModels()},
    )()
    service.model_name = "fake-model"

    with pytest.raises(ValueError) as error:
        service.analyze_athlete({"athlete_profile": {}})

    assert model_response not in str(error.value)


@pytest.mark.parametrize(
    ("model_response", "expected_reason"),
    [
        ("not json", "invalid_json"),
        ("", "empty_response"),
        ("null", "invalid_top_level_type"),
        (
            '{"analysis":"Состояние хорошее","conclusions":["Продолжайте"]}',
            None,
        ),
        (
            '```json\n{"analysis":{"overall_state":"Хорошо"}}\n```',
            None,
        ),
    ],
)
def test_gemini_analysis_handles_malformed_and_alternative_json_shapes(
    model_response,
    expected_reason,
):
    service = object.__new__(GeminiCoachService)

    class FakeModels:
        def generate_content(self, **kwargs):
            return type("Response", (), {"text": model_response})()

    service.client = type("Client", (), {"models": FakeModels()})()
    service.model_name = "fake-model"

    if expected_reason:
        with pytest.raises(GeminiResponseError) as error:
            service.analyze_athlete({"athlete_profile": {}})
        assert error.value.reason == expected_reason
    else:
        result = service.analyze_athlete({"athlete_profile": {}})
        assert isinstance(result.analysis, dict)
        assert isinstance(result.conclusions, dict)


def test_gemini_chat_builds_bounded_multimessage_context():
    captured = {}

    class FakeModels:
        def generate_content(self, **kwargs):
            captured.update(kwargs)
            return type("Response", (), {"text": "Планируйте восстановление."})()

    service = object.__new__(GeminiCoachService)
    service.client = type("Client", (), {"models": FakeModels()})()
    service.model_name = "fake-model"

    answer = service.respond_to_chat(
        {
            "athlete_profile": {"weight_kg": 72},
            "recent_workouts": [
                {
                    "activity_id": "garmin-activity-123",
                    "garmin_strength_summary": {
                        "active_set_count": 3,
                        "total_repetitions": 30,
                    },
                    "garmin_sets": [
                        {"set_type": "ACTIVE", "repetition_count": 10}
                    ],
                }
            ],
        },
        [
            {"role": "user", "content": "Цель — пробежать 10 км."},
            {"role": "assistant", "content": "Составим план."},
        ],
        "Что делать на этой неделе?",
    )

    assert answer == "Планируйте восстановление."
    contents = captured["contents"]
    assert [content.role for content in contents] == [
        "user",
        "model",
        "user",
    ]
    assert contents[0].parts[0].text.startswith(
        "Актуальный контекст спортсмена в JSON."
    )
    assert '"activity_id": "garmin-activity-123"' in (
        contents[0].parts[0].text
    )
    assert '"repetition_count": 10' in contents[0].parts[0].text
    assert contents[0].parts[1].text == "Цель — пробежать 10 км."
    assert contents[1].parts[0].text == "Составим план."
    assert contents[2].parts[0].text == "Что делать на этой неделе?"
    assert captured["config"].system_instruction
