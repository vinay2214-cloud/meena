import pytest
from fastapi.testclient import TestClient

from app.infra.settings import Settings
from app.main import create_app
from tests.conftest import ENV

WEB = "http://localhost:3000"
ALLOW_ORIGIN = "access-control-allow-origin"
ALLOW_CREDENTIALS = "access-control-allow-credentials"


def _preflight(client: TestClient, origin: str, method: str) -> tuple[int, dict[str, str]]:
    headers = {"Origin": origin, "Access-Control-Request-Method": method}
    response = client.options("/api/voice/token", headers=headers)
    return response.status_code, dict(response.headers)


def test_default_origin_can_read_the_token_without_credentials(client: TestClient) -> None:
    response = client.get("/api/voice/token", headers={"Origin": WEB})
    assert response.status_code == 200
    assert response.headers[ALLOW_ORIGIN] == WEB
    assert "Origin" in response.headers["vary"]
    assert ALLOW_CREDENTIALS not in response.headers


def test_error_responses_are_readable_too(settings: Settings) -> None:
    app = create_app(settings.model_copy(update={"kill_switch": True}))
    with TestClient(app) as client:
        response = client.get("/api/voice/token", headers={"Origin": WEB})
    assert response.status_code == 503
    assert response.headers[ALLOW_ORIGIN] == WEB


@pytest.mark.parametrize(
    "origin", ["https://evil.example.test", "http://localhost:3001", "https://localhost:3000"]
)
def test_other_origins_get_no_cors_headers(client: TestClient, origin: str) -> None:
    response = client.get("/healthz", headers={"Origin": origin})
    assert ALLOW_ORIGIN not in response.headers
    status, headers = _preflight(client, origin, "GET")
    assert status == 400
    assert ALLOW_ORIGIN not in headers


def test_preflight_allows_only_what_the_web_app_uses(client: TestClient) -> None:
    status, headers = _preflight(client, WEB, "GET")
    assert status == 200
    assert headers["access-control-allow-methods"] == "GET, POST"
    assert ALLOW_CREDENTIALS not in headers
    assert _preflight(client, WEB, "POST")[0] == 200
    for method in ("PUT", "PATCH", "DELETE"):
        assert _preflight(client, WEB, method)[0] == 400


def test_web_origins_replaces_the_default() -> None:
    env = ENV | {"WEB_ORIGINS": "https://a.example.test, https://b.example.test"}
    with TestClient(create_app(Settings.from_env(env))) as client:
        for origin in ("https://a.example.test", "https://b.example.test"):
            response = client.get("/healthz", headers={"Origin": origin})
            assert response.headers[ALLOW_ORIGIN] == origin
        assert ALLOW_ORIGIN not in client.get("/healthz", headers={"Origin": WEB}).headers
