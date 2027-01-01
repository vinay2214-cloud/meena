"""The text version: the whole pipeline over /ws/text, with a scripted model."""

import json
import time
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from starlette.testclient import WebSocketTestSession
from starlette.websockets import WebSocketDisconnect

from app.api import text_twin
from app.content import load_fixed_lines
from app.contracts_models import SSE_EVENT
from app.core.scenario import load_scenarios
from app.infra.settings import Settings
from app.main import create_app
from tests.fakes import HANG, CallLLM, FakeLLM, SteadyLLM

CONTRACTS = Path(__file__).parents[2] / "contracts"
CHAT = json.loads((CONTRACTS / "text-chat.schema.json").read_text())["oneOf"]
ERROR = next(b["properties"]["data"] for b in CHAT if b["properties"]["type"]["const"] == "error")
LINES = load_fixed_lines()
OPENING = load_scenarios()["S1"].opening_line
ORIGIN = {"Origin": "http://localhost:3000"}
BODY = {"scenario_id": "S1", "lang": "en-IN"}
NO_TAGS = ['{"events": []}']


def app_client(settings: Settings, llm: Any = None, **changes: Any) -> TestClient:
    return TestClient(create_app(settings.model_copy(update=changes), llm or SteadyLLM()))


def opened(client: TestClient) -> Any:
    session_id = client.post("/api/text/session", json=BODY).json()["session_id"]
    return client.websocket_connect(f"/ws/text/{session_id}", headers=ORIGIN)


def say(ws: WebSocketTestSession, text: str) -> None:
    ws.send_json({"v": 1, "type": "user.message", "data": {"text": text}})


def press(ws: WebSocketTestSession, kind: str) -> None:
    ws.send_json({"v": 1, "type": kind, "data": {}})


def until(ws: WebSocketTestSession, kind: str) -> list[dict[str, Any]]:
    """Frames up to the first of this type or state, each checked against its contract."""
    frames = []
    while True:
        frame = ws.receive_json()
        if frame["type"] == "error":
            assert frame.keys() == {"v", "type", "data"} and [*frame["data"]] == ERROR["required"]
            assert frame["data"]["code"] in ERROR["properties"]["code"]["enum"]
        else:
            SSE_EVENT.validate_json(json.dumps(frame))
        frames.append(frame)
        if kind in (frame["type"], frame["data"].get("state")):
            return frames


def closed(ws: WebSocketTestSession) -> bool:
    with pytest.raises(WebSocketDisconnect):
        ws.receive_json()
    return True


def texts(frames: list[dict[str, Any]]) -> list[str]:
    return [f["data"]["text"] for f in frames if f["type"] == "turn.meena.completed"]


def test_a_text_practice_from_start_to_finish(settings: Settings) -> None:
    llm = CallLLM(
        [['{"events": [{"code": "OPEN_Q", "evidence": "what worried you"}]}']],
        [["He had fever. ", "I did not sleep."]],
    )
    with app_client(settings, llm) as client:
        created = client.post("/api/text/session", json=BODY)
        session = created.json()
        assert created.headers["cache-control"] == "no-store"
        assert session["disclosure"] == LINES.disclosure
        with client.websocket_connect(f"/ws/text/{session['session_id']}", headers=ORIGIN) as ws:
            start = until(ws, "listening")
            assert start[0]["type"] == "call.started" and texts(start) == [OPENING]
            say(ws, "May I ask what worried you?")
            turn = until(ws, "listening")
            assert texts(turn) == ["He had fever. I did not sleep."]
            assert next(f["data"]["trust"] for f in turn if f["type"] == "trust.changed") == 34
            assert {f["call_id"] for f in start + turn} == {session["session_id"]}
            press(ws, "user.end")
            assert until(ws, "call.completed")[-1]["data"]["outcome"] == "DEFERRED"
            assert closed(ws)


@pytest.mark.parametrize("typed", [True, False])
def test_pause_shows_the_exit_line(client: TestClient, typed: bool) -> None:
    with opened(client) as ws:
        until(ws, "listening")
        if typed:
            say(ws, "Pause")
        else:
            press(ws, "user.pause")
        last = until(ws, "call.completed")
        assert texts(last) == [LINES.pause_exit] and last[-1]["data"]["outcome"] == "PAUSED"
        assert closed(ws)


def test_a_message_while_she_replies_interrupts_her(settings: Settings) -> None:
    llm = CallLLM([NO_TAGS, NO_TAGS], [["He had fever. ", HANG], ["Yes."]])
    with app_client(settings, llm) as client, opened(client) as ws:
        until(ws, "listening")
        say(ws, "Hello")
        until(ws, "turn.meena.delta")
        say(ws, "Sorry, go on")
        frames = until(ws, "listening")
        cut = next(f["data"] for f in frames if f["type"] == "turn.interrupted")
        assert cut["truncated_text"] == "He had fever." and texts(frames) == ["Yes."]
    assert llm.persona.cancelled == 1


def test_unreadable_frames_are_answered_and_the_chat_goes_on(client: TestClient) -> None:
    long = {"v": 1, "type": "user.message", "data": {"text": "x" * 501}}
    bad = ["{", "[]", json.dumps(long), " " * 9000, '{"v":1,"type":"user.end","data":{"a":1}}']
    with opened(client) as ws:
        until(ws, "listening")
        for raw in bad:
            ws.send_text(raw)
            error = until(ws, "error")[-1]["data"]
            assert (error["code"], error["fatal"]) == ("INVALID_REQUEST", False)
        say(ws, "   ")
        assert until(ws, "error")[-1]["data"]["code"] == "INVALID_REQUEST"
        say(ws, "ü" * 500)
        assert texts(until(ws, "listening")) == [SteadyLLM.REPLY]


def test_too_many_frames_end_the_chat(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(text_twin, "FRAMES_PER_MINUTE", 2)
    with opened(client) as ws:
        for _ in range(3):
            ws.send_text("{")
        until(ws, "error")
        until(ws, "error")
        last = until(ws, "error")[-1]["data"]
        assert (last["code"], last["fatal"]) == ("RATE_LIMITED", True) and closed(ws)


@pytest.mark.parametrize("limit", ["IDLE_SECONDS", "MAX_SECONDS"])
def test_a_quiet_or_long_chat_ends_with_a_line(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, limit: str
) -> None:
    monkeypatch.setattr(text_twin, limit, 0.05)
    with opened(client) as ws:
        last = until(ws, "call.completed")
        assert last[-1]["data"]["outcome"] == "TIMEOUT" and len(texts(last)) == 2
        assert closed(ws)


def test_a_crash_is_reported_and_the_chat_goes_on(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    with opened(client) as ws:
        until(ws, "listening")
        with monkeypatch.context() as patch:
            patch.setattr("app.core.session.CallSession.turn", None)
            say(ws, "Hello")
            assert until(ws, "listening")[-2]["data"]["code"] == "INTERNAL"
        say(ws, "Hello")
        assert texts(until(ws, "listening")) == [SteadyLLM.REPLY]


def test_a_dropped_socket_stops_the_model_and_frees_its_place(settings: Settings) -> None:
    llm = CallLLM([[HANG]], [[HANG]])
    client = app_client(settings, llm)
    with client:
        with opened(client) as ws:
            until(ws, "listening")
            say(ws, "Hello")
            until(ws, "thinking")
            assert client.app.state.text_sessions.open == 1  # type: ignore[attr-defined]
        for _ in range(100):
            if client.app.state.text_sessions.open == 0:  # type: ignore[attr-defined]
                break
            time.sleep(0.01)
        assert client.app.state.text_sessions.open == 0  # type: ignore[attr-defined]
    assert (llm.tagger.cancelled, llm.persona.cancelled) == (1, 1)


def refused(client: TestClient, session_id: str, headers: dict[str, str]) -> bool:
    with (
        pytest.raises(WebSocketDisconnect),
        client.websocket_connect(f"/ws/text/{session_id}", headers=headers),
    ):
        pass
    return True


def test_the_socket_needs_our_page_and_an_unused_id(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def new() -> str:
        return str(client.post("/api/text/session", json=BODY).json()["session_id"])

    session_id = new()
    assert refused(client, session_id, {}) and refused(client, "txt_" + "0" * 32, ORIGIN)
    assert refused(client, session_id, {"Origin": "https://evil.example.test"})
    with client.websocket_connect(f"/ws/text/{session_id}", headers=ORIGIN):
        pass  # the refusals above did not use it up
    assert refused(client, session_id, ORIGIN)
    with monkeypatch.context() as patch:
        patch.setattr(text_twin, "OPEN_WITHIN_SECONDS", 0)
        assert refused(client, new(), ORIGIN)
    with monkeypatch.context() as patch:
        patch.setattr(text_twin, "MAX_OPEN", 0)
        assert refused(client, new(), ORIGIN)


def test_logs_hold_no_words_or_ids(settings: Settings, capsys: pytest.CaptureFixture[str]) -> None:
    with app_client(settings, FakeLLM(["secret"], ["secret"])) as client:
        session = client.post("/api/text/session", json=BODY).json()
        with client.websocket_connect(f"/ws/text/{session['session_id']}", headers=ORIGIN) as ws:
            until(ws, "listening")
            ws.send_text("secret, not JSON")
            until(ws, "error")
            say(ws, "secret words")
            until(ws, "listening")
    logs = capsys.readouterr().err
    assert "text_session.created" in logs and "text.error" in logs
    private = ("secret", session["session_id"], session["browser_id"])
    assert not any(word in logs for word in private)
