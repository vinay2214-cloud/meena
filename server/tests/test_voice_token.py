import base64
import hashlib
import hmac
import json
import time
from datetime import datetime
from typing import Any

from fastapi.testclient import TestClient

from app.content import load_fixed_lines
from app.contracts_models import VoiceTokenResponse
from app.infra.limits import SlidingWindowLimiter
from app.infra.settings import Settings
from app.infra.stream_keys import stream_key
from app.main import create_app
from tests.conftest import ENV
from tests.test_contracts_models import CONTRACTS, _plain

PATH = "/api/voice/token"


def _decode(jwt: str) -> dict[str, Any]:
    """Check the HS256 signature with the API key secret and return the payload."""
    header, payload, signature = jwt.split(".")
    secret = ENV["TWILIO_API_KEY_SECRET"].encode()
    expected = hmac.new(secret, f"{header}.{payload}".encode(), hashlib.sha256).digest()
    assert base64.urlsafe_b64decode(signature + "==") == expected
    decoded: dict[str, Any] = json.loads(base64.urlsafe_b64decode(payload + "=="))
    return decoded


def test_mints_a_ten_minute_outgoing_only_token(client: TestClient) -> None:
    before = int(time.time())
    response = client.get(PATH)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    claims = _decode(body["token"])
    assert claims["iss"] == ENV["TWILIO_API_KEY_SID"]
    assert claims["sub"] == ENV["TWILIO_ACCOUNT_SID"]
    assert before + 600 <= claims["exp"] <= int(time.time()) + 600
    assert datetime.fromisoformat(body["expires_at"]).timestamp() == claims["exp"]
    grants = claims["grants"]
    assert grants["identity"] == body["identity"]
    assert grants["voice"] == {
        "outgoing": {"application_sid": ENV["TWILIO_TWIML_APP_SID"]}
    }  # no "incoming": the browser cannot receive calls


def test_identity_is_random_per_token(client: TestClient) -> None:
    identities = {client.get(PATH).json()["identity"] for _ in range(3)}
    assert len(identities) == 3
    assert all(i.startswith("trainee_") and len(i) == 24 for i in identities)


def test_kill_switch_refuses_tokens(settings: Settings) -> None:
    with TestClient(create_app(settings.model_copy(update={"kill_switch": True}))) as client:
        response = client.get(PATH)
    assert response.status_code == 503
    assert response.json()["error"] == {
        "code": "KILL_SWITCH",
        "message": load_fixed_lines().demo_busy,
    }


def test_per_ip_limit(settings: Settings) -> None:
    limited = settings.model_copy(update={"rate_limit_browser_calls_per_ip_hour": 2})
    with TestClient(create_app(limited)) as client:
        assert [client.get(PATH).status_code for _ in range(3)] == [200, 200, 429]
        assert client.get(PATH).json()["error"]["code"] == "RATE_LIMITED"


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def test_limiter_counts_each_ip_in_a_rolling_window() -> None:
    clock = FakeClock()
    limiter = SlidingWindowLimiter(limit=2, window_seconds=3600, clock=clock)
    assert limiter.allow("a") and limiter.allow("a")
    assert not limiter.allow("a")
    assert limiter.allow("b")  # another IP has its own budget
    clock.now += 3599
    assert not limiter.allow("a")
    clock.now += 1
    assert limiter.allow("a")


def test_limiter_refuses_new_ips_when_full_and_frees_idle_ones() -> None:
    clock = FakeClock()
    limiter = SlidingWindowLimiter(limit=1, window_seconds=60, clock=clock, max_keys=2)
    assert limiter.allow("a") and limiter.allow("b")
    assert not limiter.allow("c")  # full: fail closed
    clock.now += 60
    assert limiter.allow("c")  # a and b are idle now and are forgotten


class Exhausted:
    def exhausted(self) -> bool:
        return True


VOICE_TOKEN = json.loads((CONTRACTS / "voice-token.schema.json").read_text())


def _no_docs(node: Any) -> Any:
    if isinstance(node, dict):
        skip = {"description", "$schema", "$id", "$comment", "title"}
        return {k: _no_docs(v) for k, v in node.items() if k not in skip or k == "properties"}
    return node


def test_model_matches_the_voice_token_contract() -> None:
    model = _plain(VoiceTokenResponse.model_json_schema(), {})
    contract = _no_docs(VOICE_TOKEN)
    del contract["properties"]["browser_id"]  # optional until S9, when the server sends it
    assert _no_docs(model) == contract
    assert "stream_key" in VOICE_TOKEN["required"]


def test_real_response_body_matches_the_contract(client: TestClient) -> None:
    body = client.get(PATH).json()
    assert set(body) == set(VOICE_TOKEN["required"])
    VoiceTokenResponse.model_validate_json(json.dumps(body))  # strict, extra fields forbidden
    assert body["stream_key"] == stream_key(Settings.from_env(ENV).memory_key, body["identity"])


def test_exhausted_budget_refuses_tokens(settings: Settings) -> None:
    app = create_app(settings)
    app.state.budget = Exhausted()
    with TestClient(app) as client:
        response = client.get(PATH)
    assert response.status_code == 503
    assert response.json()["error"] == {
        "code": "BUDGET_EXHAUSTED",
        "message": load_fixed_lines().demo_busy,
    }


def test_kill_switch_is_checked_before_budget(settings: Settings) -> None:
    app = create_app(settings.model_copy(update={"kill_switch": True}))
    app.state.budget = Exhausted()
    with TestClient(app) as client:
        assert client.get(PATH).json()["error"]["code"] == "KILL_SWITCH"


def test_budget_is_checked_before_the_ip_limit(settings: Settings) -> None:
    app = create_app(settings.model_copy(update={"rate_limit_browser_calls_per_ip_hour": 1}))
    app.state.budget = Exhausted()
    with TestClient(app) as client:
        codes = [client.get(PATH).json()["error"]["code"] for _ in range(3)]
        assert codes == ["BUDGET_EXHAUSTED"] * 3  # never RATE_LIMITED
        app.state.budget = type("Fine", (), {"exhausted": lambda self: False})()
        assert client.get(PATH).status_code == 200  # refused requests used no allowance
