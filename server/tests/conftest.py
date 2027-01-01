from collections.abc import Callable, Iterator

import pytest
from fastapi.testclient import TestClient
from twilio.request_validator import RequestValidator

from app.infra.settings import Settings
from app.main import create_app
from tests.fakes import SteadyLLM

HOST = "meena.example.test"
TOKEN = "test-auth-token"
ENV = {
    "DATABASE_PATH": ":memory:",
    "TWILIO_AUTH_TOKEN": TOKEN,
    "PUBLIC_HOST": HOST,
    "TWILIO_ACCOUNT_SID": "AC" + "0" * 32,
    "TWILIO_API_KEY_SID": "SK" + "1" * 32,
    "TWILIO_API_KEY_SECRET": "test-api-key-secret-of-32-chars!",
    "TWILIO_TWIML_APP_SID": "AP" + "2" * 32,
    "MEMORY_KEY": "test-memory-key-of-at-least-32-chars",
    "GEMINI_API_KEY": "test-gemini-key-not-real",
}
CALL_SID = "CA" + "3" * 32
IDENTITY = "trainee_" + "4" * 16

Sign = Callable[..., dict[str, str]]


@pytest.fixture(autouse=True)
def no_live_model(monkeypatch: pytest.MonkeyPatch) -> None:
    """An app built without a scripted model must not check its key with the real provider."""
    monkeypatch.setattr("app.main.create_llm_client", lambda _settings: SteadyLLM())


@pytest.fixture
def settings() -> Settings:
    return Settings.from_env(ENV)


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings, SteadyLLM())) as test_client:
        yield test_client


@pytest.fixture
def sign() -> Sign:
    def _sign(url: str, params: dict[str, str] | None = None, token: str = TOKEN) -> dict[str, str]:
        return {"X-Twilio-Signature": RequestValidator(token).compute_signature(url, params or {})}

    return _sign
