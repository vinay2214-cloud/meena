import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.infra.settings import Settings

ENV = {"TWILIO_AUTH_TOKEN": "super-secret", "PUBLIC_HOST": "meena.example.test"}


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
    ],
)
def test_bad_settings_stop_startup_without_leaking(change: dict[str, str]) -> None:
    with pytest.raises(ValidationError) as caught:
        Settings.from_env(ENV | change)
    assert "super-secret" not in str(caught.value)


@pytest.mark.parametrize(("raw", "expected"), [("1", True), ("0", False)])
def test_kill_switch_parsing(raw: str, expected: bool) -> None:
    assert Settings.from_env(ENV | {"KILL_SWITCH": raw}).kill_switch is expected
