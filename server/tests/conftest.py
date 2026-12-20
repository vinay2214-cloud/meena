from collections.abc import Callable, Iterator

import pytest
from fastapi.testclient import TestClient
from twilio.request_validator import RequestValidator

from app.infra.settings import Settings
from app.main import create_app

HOST = "meena.example.test"
TOKEN = "test-auth-token"

Sign = Callable[..., dict[str, str]]


@pytest.fixture
def settings() -> Settings:
    return Settings.from_env({"TWILIO_AUTH_TOKEN": TOKEN, "PUBLIC_HOST": HOST})


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as test_client:
        yield test_client


@pytest.fixture
def sign() -> Sign:
    def _sign(url: str, params: dict[str, str] | None = None, token: str = TOKEN) -> dict[str, str]:
        return {"X-Twilio-Signature": RequestValidator(token).compute_signature(url, params or {})}

    return _sign
