import asyncio

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.api.sse import heartbeats
from app.infra.settings import Settings

ENV = {"TWILIO_AUTH_TOKEN": "super-secret", "PUBLIC_HOST": "meena.example.test"}


def test_healthz(client: TestClient) -> None:
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_sse_heartbeat_is_a_comment() -> None:
    async def first_two() -> list[bytes]:
        stream = heartbeats(interval=0)
        return [(await anext(stream)).encode() for _ in range(2)]

    assert all(chunk.startswith(b": heartbeat") for chunk in asyncio.run(first_two()))


@pytest.mark.parametrize(
    "change",
    [
        {"TWILIO_AUTH_TOKEN": ""},
        {"PUBLIC_HOST": ""},
        {"PUBLIC_HOST": "https://meena.example.test"},
        {"KILL_SWITCH": "maybe"},
    ],
)
def test_bad_settings_stop_startup_without_leaking(change: dict[str, str]) -> None:
    with pytest.raises(ValidationError) as caught:
        Settings.from_env(ENV | change)
    assert "super-secret" not in str(caught.value)


@pytest.mark.parametrize(("raw", "expected"), [("1", True), ("0", False)])
def test_kill_switch_parsing(raw: str, expected: bool) -> None:
    assert Settings.from_env(ENV | {"KILL_SWITCH": raw}).kill_switch is expected
