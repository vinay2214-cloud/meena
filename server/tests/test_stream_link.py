"""/twiml records which token identity started a browser call (docs/02 section 12)."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.content import load_fixed_lines
from app.infra.settings import Settings
from app.main import create_app
from tests.conftest import CALL_SID, HOST, IDENTITY, Sign

TWIML = f"https://{HOST}/twiml"


class Exhausted:
    def exhausted(self) -> bool:
        return True


def _post(client: TestClient, sign: Sign, params: dict[str, str], **sign_kw: str) -> str:
    response = client.post("/twiml", data=params, headers=sign(TWIML, params, **sign_kw))
    return f"{response.status_code} {response.text}"


def _owner(app: FastAPI) -> str | None:
    owner: str | None = app.state.event_bus.owner(CALL_SID)
    return owner


def test_browser_call_is_registered_to_its_identity(settings: Settings, sign: Sign) -> None:
    app = create_app(settings)
    with TestClient(app) as client:
        assert _post(client, sign, {"CallSid": CALL_SID, "From": f"client:{IDENTITY}"})[:3] == "200"
    assert _owner(app) == IDENTITY


@pytest.mark.parametrize(
    "params",
    [
        {"CallSid": CALL_SID, "From": "+15555550100"},  # phone call: no stream
        {"CallSid": CALL_SID},
        {"CallSid": CALL_SID, "From": "client:someone_else"},
        {"CallSid": "CA123", "From": f"client:{IDENTITY}"},
        {"CallSid": "CA" + "A" * 32, "From": f"client:{IDENTITY}"},
    ],
)
def test_other_calls_are_not_registered(
    settings: Settings, sign: Sign, params: dict[str, str]
) -> None:
    app = create_app(settings)
    with TestClient(app) as client:
        assert _post(client, sign, params)[:3] == "200"
    assert _owner(app) is None


@pytest.mark.parametrize("signing", [None, {"token": "wrong-token"}])
def test_signature_is_checked_before_registration(
    settings: Settings, sign: Sign, signing: dict[str, str] | None
) -> None:
    app = create_app(settings)
    params = {"CallSid": CALL_SID, "From": f"client:{IDENTITY}"}
    with TestClient(app) as client:
        if signing is None:
            response = client.post("/twiml", data=params)
        else:
            response = client.post("/twiml", data=params, headers=sign(TWIML, params, **signing))
    assert response.status_code == 403
    assert _owner(app) is None


@pytest.mark.parametrize("refusal", ["kill_switch", "budget"])
def test_refused_calls_speak_demo_busy_and_register_nothing(
    settings: Settings, sign: Sign, refusal: str
) -> None:
    app = create_app(settings.model_copy(update={"kill_switch": refusal == "kill_switch"}))
    if refusal == "budget":
        app.state.budget = Exhausted()
    with TestClient(app) as client:
        body = _post(client, sign, {"CallSid": CALL_SID, "From": f"client:{IDENTITY}"})
    assert body.startswith("200") and load_fixed_lines().demo_busy in body
    assert "<Hangup" in body and "ConversationRelay" not in body
    assert _owner(app) is None


def test_token_to_stream_end_to_end(settings: Settings, sign: Sign) -> None:
    app = create_app(settings.model_copy(update={"sse_max_seconds": 0.1}))
    with TestClient(app) as client:
        mine, theirs = client.get("/api/voice/token").json(), client.get("/api/voice/token").json()
        _post(client, sign, {"CallSid": CALL_SID, "From": f"client:{mine['identity']}"})
        stream = f"/sse/calls/{CALL_SID}?key="
        assert client.get(stream + mine["stream_key"]).status_code == 200
        assert client.get(stream + theirs["stream_key"]).status_code == 404
