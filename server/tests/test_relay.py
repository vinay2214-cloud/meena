import asyncio
import json
import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.content import load_fixed_lines
from app.infra.settings import Settings
from app.main import create_app
from app.relay import live_calls, ws_relay
from tests.conftest import CALL_SID, HOST, IDENTITY, Sign
from tests.fakes import HANG, CallLLM, FakeLLM, SteadyLLM

LINES = load_fixed_lines()
URL = f"wss://{HOST}/ws/relay"
SETUP = {"type": "setup", "callSid": CALL_SID, "customParameters": {"scenario": "S1"}}
REPLY = [f"{SteadyLLM.REPLY} ", ""]
NO_TAGS = ['{"events": []}']


@pytest.fixture(autouse=True)
def instant_speech(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(live_calls, "WORDS_PER_SECOND", 1e6)


def _text(token: str) -> dict[str, object]:
    return {"type": "text", "token": token, "last": True}


def _end(reason: str) -> dict[str, object]:
    return {"type": "end", "handoffData": json.dumps({"reason": reason})}


def _prompt(words: str, last: bool = True) -> dict[str, object]:
    return {"type": "prompt", "voicePrompt": words, "last": last}


def _heard(ws: Any) -> list[str]:
    """The tokens of one reply."""
    tokens = []
    while True:
        frame = ws.receive_json()
        assert frame["type"] == "text", frame
        tokens.append(frame["token"])
        if frame["last"]:
            return tokens


def _app(settings: Settings, llm: FakeLLM | None = None, **limits: float) -> FastAPI:
    app = create_app(settings.model_copy(update=limits), llm or SteadyLLM())
    app.state.event_bus.register(CALL_SID, IDENTITY)
    return app


def _events(app: FastAPI) -> list[dict[str, Any]]:
    stream = app.state.event_bus.subscribe(CALL_SID)
    return [json.loads(item) for _, item in stream.backlog]


def _kinds(app: FastAPI) -> list[str]:
    return [e["data"].get("state", e["type"]) for e in _events(app)]


def test_a_browser_call_shows_up_live_on_the_console(settings: Settings, sign: Sign) -> None:
    app = _app(settings, CallLLM([NO_TAGS], [["He had fever. I did not sleep."]]))
    with TestClient(app) as client:
        with client.websocket_connect("/ws/relay", headers=sign(URL)) as ws:
            ws.send_json(SETUP)
            ws.send_json(_prompt("Hello Meena"))
            assert _heard(ws) == ["He had fever. ", "I did not sleep. ", ""]
        params = {"CallSid": CALL_SID, "SessionStatus": "completed"}
        url = f"https://{HOST}/connect-action"
        client.post("/connect-action", data=params, headers=sign(url, params))
    kinds = _kinds(app)
    assert kinds[:4] == ["call.started", "disclosure", "trust.changed", "turn.meena.completed"]
    turn = kinds[kinds.index("turn.user") :]
    assert [kind for kind in turn if kind != "listening"] == [
        "turn.user", "thinking", "turn.tags", "trust.changed", "speaking",
        "turn.meena.delta", "turn.meena.delta", "turn.meena.completed", "ended", "call.completed",
    ]  # fmt: skip
    assert _events(app)[-1]["data"]["outcome"] == "DEFERRED"


def test_answers_final_prompts_only(client: TestClient, sign: Sign) -> None:
    with client.websocket_connect("/ws/relay", headers=sign(URL)) as ws:
        ws.send_json(SETUP)
        ws.send_json(_prompt("Hel", last=False))
        ws.send_json({"type": "interrupt", "utteranceUntilInterrupt": "x"})
        ws.send_json({"type": "dtmf", "digit": "1"})
        ws.send_json(_prompt("Hello Meena"))
        assert _heard(ws) == REPLY


@pytest.mark.parametrize(
    "frame",
    [_prompt("Pause"), _prompt("I'm not ready. Please pause."), {"type": "dtmf", "digit": "0"}],
)
def test_pause_ends_the_session_before_anything_is_spoken(
    settings: Settings, sign: Sign, frame: dict[str, object]
) -> None:
    app = _app(settings)
    with TestClient(app) as client, client.websocket_connect("/ws/relay", headers=sign(URL)) as ws:
        ws.send_json(SETUP)
        ws.send_json(frame)
        assert ws.receive_json() == _end("pause")
    assert _kinds(app)[-2:] == ["paused", "call.completed"]


def test_meena_finishes_her_goodbye_before_the_call_ends(
    settings: Settings, sign: Sign, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(live_calls, "WORDS_PER_SECOND", 20)
    llm = CallLLM(
        [['{"events": [], "safety": {"abuse": true}}']],
        [["Not said."], ["I am going now, goodbye."]],
    )
    with (
        TestClient(_app(settings, llm)) as client,
        client.websocket_connect("/ws/relay", headers=sign(URL)) as ws,
    ):
        ws.send_json(_prompt("You fool"))
        assert _heard(ws) == ["I am going now, goodbye. ", ""]
        spoken = time.monotonic()
        ws.send_json(_prompt("Wait"))  # too late: not answered
        assert ws.receive_json() == _end("meena_ended")
        assert time.monotonic() - spoken > 0.2  # five words at the test's speed, and more


def test_bad_input_speaks_and_keeps_the_call(client: TestClient, sign: Sign) -> None:
    with client.websocket_connect("/ws/relay", headers=sign(URL)) as ws:
        ws.send_text("{not json")
        assert ws.receive_json() == _text(LINES.bad_line)
        ws.send_bytes(b"\x00")
        assert ws.receive_json() == _text(LINES.bad_line)
        ws.send_json(_prompt(" "))
        assert ws.receive_json() == _text(LINES.bad_line)
        ws.send_json({"type": "error", "description": "Invalid message received"})
        assert ws.receive_json() == _text(LINES.system_trouble)
        ws.send_json({"type": "brand-new"})
        ws.send_json(_prompt("Still here?"))
        assert _heard(ws) == REPLY


def test_an_interruption_stops_the_model_and_reaches_the_console(
    settings: Settings, sign: Sign
) -> None:
    llm = CallLLM([NO_TAGS, NO_TAGS], [["He had fever last time. ", HANG], ["Yes."]])
    app = _app(settings, llm)
    with TestClient(app) as client, client.websocket_connect("/ws/relay", headers=sign(URL)) as ws:
        ws.send_json(SETUP)
        ws.send_json(_prompt("Hello"))
        assert ws.receive_json()["token"] == "He had fever last time. "
        ws.send_json(
            {
                "type": "interrupt",
                "utteranceUntilInterrupt": "He had fe",
                "durationUntilInterruptMs": 700,
            }
        )
        ws.send_json(_prompt("Sorry, go on"))
        assert _heard(ws) == ["Yes. ", ""]
    assert llm.persona.cancelled == 1
    cut = next(e["data"] for e in _events(app) if e["type"] == "turn.interrupted")
    assert cut == {"idx": 2, "truncated_text": "He had fe", "duration_until_interrupt_ms": 700}


def test_a_new_prompt_replaces_the_turn_in_progress(settings: Settings, sign: Sign) -> None:
    llm = CallLLM([[HANG], NO_TAGS], [["Not said."], ["Yes."]])
    with (
        TestClient(_app(settings, llm)) as client,
        client.websocket_connect("/ws/relay", headers=sign(URL)) as ws,
    ):
        ws.send_json(_prompt("Hello Meena may I"))
        time.sleep(0.1)
        ws.send_json(_prompt("ask why"))
        assert _heard(ws) == ["Yes. ", ""]
    assert "Hello Meena may I ask why" in llm.tagger.requests[1].messages[0].text


def test_handler_error_speaks_fallback(
    client: TestClient, sign: Sign, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.core.session.CallSession.turn", None)
    with client.websocket_connect("/ws/relay", headers=sign(URL)) as ws:
        ws.send_json(_prompt("Hi"))
        assert ws.receive_json() == _text(LINES.system_trouble)


class StalledSocket:
    """A peer that never takes a frame."""

    async def send_json(self, _payload: object) -> None:
        await asyncio.Event().wait()

    async def receive(self) -> dict[str, object]:
        await asyncio.Event().wait()
        raise AssertionError

    async def close(self) -> None:
        await asyncio.Event().wait()


@pytest.mark.parametrize(
    "send",
    [
        lambda ws: ws_relay._speak(ws, "Hi"),
        lambda ws: ws_relay._end_session(ws, "idle"),
    ],
)
def test_stalled_peer_cannot_hold_the_handler(
    monkeypatch: pytest.MonkeyPatch, send: Callable[[Any], Awaitable[None]]
) -> None:
    monkeypatch.setattr(ws_relay, "SEND_TIMEOUT_SECONDS", 0.05)

    async def run() -> float:
        start = time.monotonic()
        with pytest.raises(ws_relay.SendTimeoutError):
            await send(StalledSocket())
        return time.monotonic() - start

    assert asyncio.run(run()) < 1


def test_end_session_closes_a_peer_that_stays_open(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ws_relay, "SEND_TIMEOUT_SECONDS", 0.05)
    monkeypatch.setattr(ws_relay, "END_GRACE_SECONDS", 0.05)
    closed: list[bool] = []

    class SilentPeer(StalledSocket):
        async def send_json(self, _payload: object) -> None:
            return None

        async def close(self) -> None:
            closed.append(True)

    asyncio.run(ws_relay._end_session(SilentPeer(), "idle"))  # type: ignore[arg-type]
    assert closed == [True]


def test_logs_carry_types_only(
    client: TestClient, sign: Sign, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    with client.websocket_connect("/ws/relay", headers=sign(URL)) as ws:
        ws.send_json({"type": "secret words"})
        ws.send_json({"type": "error", "description": "secret words"})
        ws.receive_json()
        ws.send_json(_prompt("secret words"))
        _heard(ws)
    seen = [r.__dict__["fields"]["type"] for r in caplog.records if r.message == "relay.message"]
    assert seen == ["unknown", "error", "prompt"]
    assert "secret words" not in str([vars(record) for record in caplog.records])


def test_silence_brings_two_nudges_then_a_graceful_close(
    settings: Settings, sign: Sign, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ws_relay, "NUDGE_AFTER_SECONDS", (0.1, 0.2))
    app = _app(settings, relay_idle_seconds=0.3)
    with TestClient(app) as client, client.websocket_connect("/ws/relay", headers=sign(URL)) as ws:
        ws.send_json(SETUP)
        assert ws.receive_json() == _text(LINES.nudge_1)
        assert ws.receive_json() == _text(LINES.nudge_2)
        assert ws.receive_json() == _end("idle")
    assert _events(app)[-1]["data"]["outcome"] == "TIMEOUT"


def test_a_connection_that_says_nothing_is_closed(settings: Settings, sign: Sign) -> None:
    with (
        TestClient(_app(settings, relay_idle_seconds=0.1)) as client,
        client.websocket_connect("/ws/relay", headers=sign(URL)) as ws,
    ):
        assert ws.receive_json() == _end("idle")


@pytest.mark.parametrize(
    "frame",
    [
        SETUP,
        {"type": "info", "name": "x"},
        {"type": "dtmf", "digit": "1"},
        {"type": "interrupt", "utteranceUntilInterrupt": "x"},
        {"type": "brand-new"},
        _prompt(" ", last=False),
    ],
)
def test_only_caller_speech_keeps_a_call_alive(
    settings: Settings, sign: Sign, frame: dict[str, object]
) -> None:
    with (
        TestClient(_app(settings, relay_idle_seconds=0.3)) as client,
        client.websocket_connect("/ws/relay", headers=sign(URL)) as ws,
    ):
        for _ in range(6):  # 0.6 s of frames, twice the idle limit
            ws.send_json(frame)
            time.sleep(0.1)
        assert ws.receive_json() == _end("idle")


def test_partial_prompts_keep_a_call_alive(settings: Settings, sign: Sign) -> None:
    with (
        TestClient(_app(settings, relay_idle_seconds=0.3)) as client,
        client.websocket_connect("/ws/relay", headers=sign(URL)) as ws,
    ):
        for _ in range(6):
            ws.send_json(_prompt("I was", last=False))
            time.sleep(0.1)
        ws.send_json(_prompt("I was saying"))
        assert _heard(ws) == REPLY


def test_a_reconnect_resumes_the_call_and_its_time_limit(settings: Settings, sign: Sign) -> None:
    llm = CallLLM([NO_TAGS, [HANG]], [["Yes."], ["Not said."]])
    app = _app(settings, llm, max_call_seconds=0.6)
    started = time.monotonic()
    with TestClient(app) as client:
        with client.websocket_connect("/ws/relay", headers=sign(URL)) as ws:
            ws.send_json(SETUP)
            ws.send_json(_prompt("Hello"))
            assert _heard(ws) == ["Yes. ", ""]
            ws.send_json(_prompt("May I ask"))
            time.sleep(0.2)  # the connection drops while Meena is thinking
        with client.websocket_connect("/ws/relay", headers=sign(URL)) as ws:
            ws.send_json({**SETUP, "connectionType": "reconnect"})
            assert ws.receive_json() == _text(LINES.bad_line)  # "can you say that again?"
            assert ws.receive_json() == _end("time_limit")
    assert time.monotonic() - started < 1.1  # the limit did not start again
    kinds = _kinds(app)
    assert kinds.count("call.started") == kinds.count("call.completed") == 1


def test_a_second_connection_takes_over_a_half_open_one(settings: Settings, sign: Sign) -> None:
    app = _app(settings, relay_idle_seconds=0.4)
    with (
        TestClient(app) as client,
        client.websocket_connect("/ws/relay", headers=sign(URL)) as old,
    ):
        old.send_json(SETUP)
        time.sleep(0.1)
        with client.websocket_connect("/ws/relay", headers=sign(URL)) as new:
            new.send_json(SETUP)
            for _ in range(5):
                new.send_json(_prompt("Still talking"))
                assert _heard(new) == REPLY
                time.sleep(0.1)
    assert _kinds(app).count("call.completed") == 0  # the old one did not time the call out


def test_a_dropped_call_that_never_returns_is_finished(
    settings: Settings, sign: Sign, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(live_calls, "RECONNECT_SECONDS", 0.1)
    app = _app(settings)
    with TestClient(app) as client:
        with client.websocket_connect("/ws/relay", headers=sign(URL)) as ws:
            ws.send_json(SETUP)
        time.sleep(0.3)
        assert app.state.live_calls._calls == {}
    assert _kinds(app)[-1] == "call.completed"
