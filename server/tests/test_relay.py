import asyncio
import json
import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.content import FixedLines, load_fixed_lines
from app.infra.settings import Settings
from app.main import create_app
from app.relay import ws_relay
from app.relay.ws_relay import Reply
from tests.conftest import HOST, Sign

LINES = load_fixed_lines()
HEARD = LINES.filler[0]  # the fixed answer to an ordinary prompt
URL = f"wss://{HOST}/ws/relay"


def _text(token: str) -> dict[str, object]:
    return {"type": "text", "token": token, "last": True}


def _end(reason: str) -> dict[str, object]:
    return {"type": "end", "handoffData": json.dumps({"reason": reason})}


def test_answers_final_prompts_only(client: TestClient, sign: Sign) -> None:
    with client.websocket_connect("/ws/relay", headers=sign(URL)) as ws:
        ws.send_json({"type": "setup", "callSid": "CA0", "from": "+15550100"})
        ws.send_json({"type": "prompt", "voicePrompt": "Hel", "last": False})
        ws.send_json({"type": "interrupt", "utteranceUntilInterrupt": "x"})
        ws.send_json({"type": "dtmf", "digit": "0"})
        ws.send_json({"type": "prompt", "voicePrompt": "Hello Meena", "last": True})
        assert ws.receive_json() == _text(HEARD)


@pytest.mark.parametrize(
    ("words", "line"),
    [
        ("Give two grams now.", LINES.bad_line),
        ("Give 2 g now.", LINES.bad_line),
        ("Your child has measles.", LINES.bad_line),
        ("Give Dolo650.", LINES.bad_line),
        ("Go to the hospital at 103.", LINES.bad_line),
        ("Rub some warm oil on it.", HEARD),  # not recognised as clinical: still not repeated
    ],
)
def test_the_callers_words_are_never_spoken_back(
    client: TestClient, sign: Sign, words: str, line: str
) -> None:
    with client.websocket_connect("/ws/relay", headers=sign(URL)) as ws:
        ws.send_json({"type": "prompt", "voicePrompt": words})
        assert ws.receive_json() == _text(line)


@pytest.mark.parametrize("words", ["Pause", "I'm not ready. Please pause.", "Pause, 5 ml"])
def test_pause_ends_the_session_before_anything_is_spoken(
    client: TestClient, sign: Sign, words: str
) -> None:
    with client.websocket_connect("/ws/relay", headers=sign(URL)) as ws:
        ws.send_json({"type": "prompt", "voicePrompt": words})
        assert ws.receive_json() == _end("pause")


def test_bad_input_speaks_and_keeps_the_call(client: TestClient, sign: Sign) -> None:
    with client.websocket_connect("/ws/relay", headers=sign(URL)) as ws:
        ws.send_text("{not json")
        assert ws.receive_json() == _text(LINES.bad_line)
        ws.send_bytes(b"\x00")
        assert ws.receive_json() == _text(LINES.bad_line)
        ws.send_json({"type": "prompt", "voicePrompt": " "})
        assert ws.receive_json() == _text(LINES.bad_line)
        ws.send_json({"type": "prompt", "voicePrompt": "Still here?"})
        assert ws.receive_json() == _text(HEARD)


def test_twilio_error_frame_speaks_system_trouble(client: TestClient, sign: Sign) -> None:
    with client.websocket_connect("/ws/relay", headers=sign(URL)) as ws:
        ws.send_json({"type": "error", "description": "Invalid message received"})
        assert ws.receive_json() == _text(LINES.system_trouble)
        ws.send_json({"type": "prompt", "voicePrompt": "Hello"})
        assert ws.receive_json() == _text(HEARD)


@pytest.mark.parametrize(
    ("raw", "speaks", "spoke"),
    [
        ('{"type": "prompt", "voicePrompt": "Hi"}', HEARD, True),
        ('{"type": "prompt", "voicePrompt": "Hi", "last": false}', None, True),
        ('{"type": "prompt", "voicePrompt": " "}', LINES.bad_line, False),
        ('{"type": "setup"}', None, False),
        ('{"type": "dtmf", "digit": "1"}', None, False),
        ('{"type": "info"}', None, False),
        ('{"type": "brand-new"}', None, False),
        ('{"type": "error"}', LINES.system_trouble, False),
        ("{not json", LINES.bad_line, False),
    ],
)
def test_reply_rules(raw: str, speaks: str | None, spoke: bool) -> None:
    assert ws_relay.reply_to(raw, LINES) == Reply(speaks, caller_spoke=spoke)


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


@pytest.mark.parametrize(
    "raw", ['{"type": "brand-new"}', '{"type": "brand-new", "voicePrompt": 5}', '{"other": 1}']
)
def test_unknown_or_odd_types_never_crash(client: TestClient, sign: Sign, raw: str) -> None:
    with client.websocket_connect("/ws/relay", headers=sign(URL)) as ws:
        ws.send_text(raw)
        ws.send_json({"type": "prompt", "voicePrompt": "Hello"})
        reply = ws.receive_json()
        if reply != _text(HEARD):  # odd shapes get the bad-line prompt first
            assert reply == _text(LINES.bad_line)
            assert ws.receive_json() == _text(HEARD)


def test_handler_error_speaks_fallback(
    client: TestClient, sign: Sign, monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom(_raw: str, _lines: FixedLines) -> Reply:
        raise RuntimeError("boom")

    monkeypatch.setattr(ws_relay, "reply_to", boom)
    with client.websocket_connect("/ws/relay", headers=sign(URL)) as ws:
        ws.send_json({"type": "prompt", "voicePrompt": "Hi"})
        assert ws.receive_json() == _text(LINES.system_trouble)


def test_logs_carry_types_only(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO):
        ws_relay.reply_to('{"type":"prompt","voicePrompt":"secret words"}', LINES)
        ws_relay.reply_to('{"type":"secret words"}', LINES)
        ws_relay.reply_to('{"type":"error","description":"secret words"}', LINES)
    assert [getattr(r, "fields", {}).get("type") for r in caplog.records] == [
        "prompt",
        "unknown",
        "error",
    ]
    assert "secret words" not in str([vars(record) for record in caplog.records])


def _timed_client(settings: Settings, **limits: float) -> TestClient:
    return TestClient(create_app(settings.model_copy(update=limits)))


def test_idle_caller_gets_closed(settings: Settings, sign: Sign) -> None:
    with (
        _timed_client(settings, relay_idle_seconds=0.2) as client,
        client.websocket_connect("/ws/relay", headers=sign(URL)) as ws,
    ):
        ws.send_json({"type": "setup", "callSid": "CA0"})
        assert ws.receive_json() == _end("idle")


@pytest.mark.parametrize(
    "frame",
    [
        {"type": "setup", "callSid": "CA0"},
        {"type": "info", "name": "x"},
        {"type": "dtmf", "digit": "1"},
        {"type": "interrupt", "utteranceUntilInterrupt": "x"},
        {"type": "brand-new"},
        {"type": "prompt", "voicePrompt": " ", "last": False},
    ],
)
def test_only_caller_speech_keeps_a_call_alive(
    settings: Settings, sign: Sign, frame: dict[str, object]
) -> None:
    with (
        _timed_client(settings, relay_idle_seconds=0.4) as client,
        client.websocket_connect("/ws/relay", headers=sign(URL)) as ws,
    ):
        for _ in range(8):  # 0.8 s of frames, twice the idle limit
            ws.send_json(frame)
            time.sleep(0.1)
        assert ws.receive_json() == _end("idle")


def test_partial_prompts_keep_a_call_alive(settings: Settings, sign: Sign) -> None:
    with (
        _timed_client(settings, relay_idle_seconds=0.4) as client,
        client.websocket_connect("/ws/relay", headers=sign(URL)) as ws,
    ):
        for _ in range(8):
            ws.send_json({"type": "prompt", "voicePrompt": "I was", "last": False})
            time.sleep(0.1)
        ws.send_json({"type": "prompt", "voicePrompt": "I was saying", "last": True})
        assert ws.receive_json() == _text(HEARD)


def test_call_time_limit_ends_an_active_call(settings: Settings, sign: Sign) -> None:
    with (
        _timed_client(settings, max_call_seconds=0.3, relay_idle_seconds=10) as client,
        client.websocket_connect("/ws/relay", headers=sign(URL)) as ws,
    ):
        for _ in range(100):  # an active caller: prompts keep the idle timer fresh
            ws.send_json({"type": "prompt", "voicePrompt": "Hi"})
            reply = ws.receive_json()
            if reply != _text(HEARD):
                break
            time.sleep(0.02)
        assert reply == _end("time_limit")
