"""Every failed model call and every fallback line leaves its cause in the log, and no words."""

import asyncio
import json
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.content import load_fixed_lines
from app.core.facts import load_facts
from app.core.persona import Persona
from app.core.rubric import load_rubric
from app.core.scenario import load_scenarios
from app.core.state_engine import start_call
from app.core.tagger import Tagger, TurnContext
from app.infra.settings import Settings
from app.llm.base import Cause, LLMError, LLMRejectedError, LLMReply, Message, Usage
from app.main import create_app
from tests.fakes import FakeLLM, SteadyLLM

GONE = LLMError("unavailable", Usage(9, 2), Cause("ClientError", 404, "NOT_FOUND"))
GONE_FIELDS = {
    "reason": "unavailable", "error": "ClientError", "http_status": 404, "code": "NOT_FOUND",
    "finish_reason": None, "input_tokens": 9, "output_tokens": 2,
}  # fmt: skip


def logged(caplog: pytest.LogCaptureFixture, event: str) -> list[dict[str, Any]]:
    return [r.__dict__["fields"] for r in caplog.records if r.message == event]


def test_a_failed_tagger_call_logs_its_cause(caplog: pytest.LogCaptureFixture) -> None:
    busy = LLMError("unavailable", Usage(9, 2), Cause("ServerError", 503, "UNAVAILABLE"))
    llm = FakeLLM([busy], ["secret, not JSON"])
    asyncio.run(Tagger(llm, load_facts()).tag("secret words", TurnContext(30, "guarded")))
    first, second = logged(caplog, "tagger.failed")
    busy_fields = {"error": "ServerError", "http_status": 503, "code": "UNAVAILABLE"}
    assert first == {"attempt": 1, **GONE_FIELDS, **busy_fields}
    assert second["reason"] == "invalid" and second["error"] == "ValidationError"
    assert "secret" not in str([vars(record) for record in caplog.records])


@pytest.mark.parametrize(
    ("script", "expected"),
    [
        ([GONE], GONE_FIELDS),
        (["Give him 5 ml."], {"reason": "filter_trip"}),
        (["*sighs*"], {"reason": "nothing_to_say"}),
    ],
)
def test_a_fallback_line_logs_its_cause(
    caplog: pytest.LogCaptureFixture, script: list[Any], expected: dict[str, object]
) -> None:
    scenario = load_scenarios()["S1"]
    state = start_call(scenario.engine_rules(), load_rubric())
    persona = Persona(FakeLLM(script), load_fixed_lines(), timeout_s=1)

    async def run() -> None:
        history = [Message("user", "secret words")]
        async for _ in persona.reply(scenario, state, "stay_guarded", history):
            pass

    asyncio.run(run())
    (fields,) = logged(caplog, "persona.fallback")
    assert expected.items() <= fields.items()
    assert not any(word in str(fields) for word in ("secret", "sighs", "ml"))


class Unverified(SteadyLLM):
    def __init__(self, error: Exception) -> None:
        super().__init__()
        self.error = error

    async def verify(self) -> None:
        raise self.error


def printed(capsys: pytest.CaptureFixture[str], event: str) -> dict[str, Any]:
    """create_app() replaces the log handlers, so read the real JSON output."""
    lines: list[dict[str, Any]] = [
        json.loads(line) for line in capsys.readouterr().err.splitlines()
    ]
    return next(line for line in lines if line["event"] == event)


def test_a_rejected_key_or_model_stops_startup(
    settings: Settings, capsys: pytest.CaptureFixture[str]
) -> None:
    app = create_app(settings, Unverified(LLMRejectedError("fix GEMINI_MODEL")))
    with pytest.raises(LLMRejectedError), TestClient(app):
        pass
    line = printed(capsys, "startup.llm_rejected")
    assert line["level"] == "CRITICAL" and line["detail"] == "fix GEMINI_MODEL"


def test_an_outage_at_startup_is_logged_but_the_server_runs(
    settings: Settings, capsys: pytest.CaptureFixture[str]
) -> None:
    with TestClient(create_app(settings, Unverified(GONE))) as client:
        assert client.get("/healthz").status_code == 200
    assert GONE_FIELDS.items() <= printed(capsys, "startup.llm_unverified").items()


def test_usage_and_finish_reason_survive_a_filter_trip(caplog: pytest.LogCaptureFixture) -> None:
    class Tripping(SteadyLLM):
        async def stream(self, request: Any, *, timeout_s: float) -> Any:
            yield LLMReply("Give 5 ml. ", Usage(40, 6), "STOP")

    scenario = load_scenarios()["S1"]
    state = start_call(scenario.engine_rules(), load_rubric())
    persona = Persona(Tripping(), load_fixed_lines(), timeout_s=1)

    async def run() -> None:
        async for _ in persona.reply(scenario, state, "stay_guarded", [Message("user", "Hi")]):
            pass

    asyncio.run(run())
    (fields,) = logged(caplog, "persona.fallback")
    assert (fields["finish_reason"], fields["output_tokens"]) == ("STOP", 6)
