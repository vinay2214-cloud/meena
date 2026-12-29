import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.infra.settings import Settings
from tests.conftest import ENV as BASE_ENV

ENV = BASE_ENV | {
    "TWILIO_AUTH_TOKEN": "super-secret",
    "TWILIO_API_KEY_SECRET": "super-secret",
    "MEMORY_KEY": "super-secret" * 3,
    "GEMINI_API_KEY": "super-secret" * 3,
}


def test_healthz(client: TestClient) -> None:
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize(
    "change",
    [
        {"TWILIO_AUTH_TOKEN": ""},
        {"PUBLIC_HOST": ""},
        {"PUBLIC_HOST": "https://meena.example.test"},
        {"KILL_SWITCH": "maybe"},
        {"MAX_CALL_SECONDS": "0"},
        {"SSE_MAX_CONNECTIONS": "-1"},
        {"RATE_LIMIT_BROWSER_CALLS_PER_IP_HOUR": "0"},
        {"MONTHLY_BUDGET_USD": "0"},
        {"MONTHLY_BUDGET_USD": "ten"},
        {"TWILIO_API_KEY_SECRET": ""},
        {"MEMORY_KEY": ""},
        {"MEMORY_KEY": "super-secret"},
        {"MEMORY_KEY": "generate_a_long_random_string"},
        {"GEMINI_API_KEY": ""},
        {"GEMINI_API_KEY": "replace_me"},
        {"LLM_PROVIDER": "anthropic"},  # no adapter yet (S12)
        {"LLM_TIMEOUT_MS": "0"},
        {"WEB_ORIGINS": "*"},
        {"WEB_ORIGINS": "http://localhost:3000,https://*.example.test"},
        {"WEB_ORIGINS": "https://meena.example.test/"},
        {"WEB_ORIGINS": "null"},
        {"TWILIO_ACCOUNT_SID": "ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"},
        {"TWILIO_API_KEY_SID": "SKxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"},
        {"TWILIO_TWIML_APP_SID": "APxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"},
    ],
)
def test_bad_settings_stop_startup_without_leaking(change: dict[str, str]) -> None:
    with pytest.raises(ValidationError) as caught:
        Settings.from_env(ENV | change)
    assert "super-secret" not in str(caught.value)


@pytest.mark.parametrize(("raw", "expected"), [("1", True), ("0", False)])
def test_kill_switch_parsing(raw: str, expected: bool) -> None:
    assert Settings.from_env(ENV | {"KILL_SWITCH": raw}).kill_switch is expected


def test_monthly_budget_defaults_to_ten_dollars() -> None:
    assert Settings.from_env(ENV).monthly_budget_usd == 10
    assert Settings.from_env(ENV | {"MONTHLY_BUDGET_USD": "25.5"}).monthly_budget_usd == 25.5
