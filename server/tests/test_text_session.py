"""Starting the text version: who may, and what the browser gets back."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.api import text_twin
from app.content import load_fixed_lines
from app.contracts_models import TextSessionResponse
from app.infra.browser_id import valid_or_new
from app.infra.settings import Settings
from app.main import create_app
from tests.fakes import SteadyLLM

BODY = {"scenario_id": "S1", "lang": "en-IN"}


def app_client(settings: Settings, llm: Any = None, **changes: Any) -> TestClient:
    return TestClient(create_app(settings.model_copy(update=changes), llm or SteadyLLM()))


def test_a_session_comes_with_the_disclosure(
    client: TestClient, capsys: pytest.CaptureFixture[str]
) -> None:
    response = client.post("/api/text/session", json=BODY)
    session = TextSessionResponse.model_validate_json(response.text)
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    assert session.disclosure == load_fixed_lines().disclosure
    logs = capsys.readouterr().err
    assert session.session_id not in logs and session.browser_id not in logs


def test_sessions_waiting_to_be_opened_are_capped(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(text_twin, "MAX_WAITING", 1)
    statuses = [client.post("/api/text/session", json=BODY).status_code for _ in range(2)]
    assert statuses == [200, 429]


@pytest.mark.parametrize(
    "body", ["{", '{"scenario_id":"S99","lang":"en-IN"}', '{"scenario_id":"S1","lang":"hi-IN"}',
             '{"scenario_id":"S1","lang":"en-IN","to":"+15550000000"}', "x" * 5000],
)  # fmt: skip
def test_a_bad_session_request_is_refused(client: TestClient, body: str) -> None:
    response = client.post("/api/text/session", content=body)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_REQUEST"


def test_limits_budget_and_kill_switch(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    with app_client(settings, rate_limit_text_sessions_per_ip_hour=1, kill_switch=True) as client:
        # The kill switch message sends callers here, so it must not close this.
        statuses = [client.post("/api/text/session", json=BODY).status_code for _ in range(2)]
        assert statuses == [200, 429]
        monkeypatch.setattr("app.infra.budget.NoBudget.exhausted", lambda _self: True)
        response = client.post("/api/text/session", json=BODY)
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "BUDGET_EXHAUSTED"


def test_a_browser_keeps_its_id_only_if_we_signed_it(client: TestClient) -> None:
    def sent(header: str | None) -> str:
        headers = {"X-Browser-Id": header} if header else {}
        response = client.post("/api/text/session", json=BODY, headers=headers)
        return str(response.json()["browser_id"])

    mine = sent(None)
    assert sent(mine) == mine
    forged = mine[:-1] + ("0" if mine[-1] != "0" else "1")
    assert sent(forged) not in (forged, mine) and sent("x") != "x"
    assert valid_or_new(SecretStr("another key of at least 32 characters"), mine) != mine
