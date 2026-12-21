import json
import logging
import time

import pytest
from fastapi.testclient import TestClient

from app.content import FixedLines, load_fixed_lines
from app.infra.settings import Settings
from app.main import create_app
from app.relay import ws_relay
from app.relay.ws_relay import Reply
from tests.conftest import HOST, Sign

LINES = load_fixed_lines()
URL = f"wss://{HOST}/ws/relay"


def _text(token: str) -> dict[str, object]:
    return {"type": "text", "token": token, "last": True}


def _end(reason: str) -> dict[str, object]:
    return {"type": "end", "handoffData": json.dumps({"reason": reason})}


def test_echoes_final_prompts_only(client: TestClient, sign: Sign) -> None:
    with client.websocket_connect("/ws/relay", headers=sign(URL)) as ws:
        ws.send_json({"type": "setup", "callSid": "CA0", "from": "+15550100"})
        ws.send_json({"type": "prompt", "voicePrompt": "Hel", "last": False})
        ws.send_json({"type": "interrupt", "utteranceUntilInterrupt": "x"})
        ws.send_json({"type": "dtmf", "digit": "0"})
        ws.send_json({"type": "prompt", "voicePrompt": "Hello Meena", "last": True})
        assert ws.receive_json() == _text("Hello Meena")


def test_bad_input_speaks_and_keeps_the_call(client: TestClient, sign: Sign) -> None:
    with client.websocket_connect("/ws/relay", headers=sign(URL)) as ws:
        ws.send_text("{not json")
        assert ws.receive_json() == _text(LINES.bad_line)
        ws.send_bytes(b"\x00")
        assert ws.receive_json() == _text(LINES.bad_line)
        ws.send_json({"type": "prompt", "voicePrompt": " "})
        assert ws.receive_json() == _text(LINES.bad_line)
        ws.send_json({"type": "prompt", "voicePrompt": "Still here?"})
        assert ws.receive_json() == _text("Still here?")


def test_twilio_error_frame_speaks_system_trouble(client: TestClient, sign: Sign) -> None:
    with client.websocket_connect("/ws/relay", headers=sign(URL)) as ws:
        ws.send_json({"type": "error", "description": "Invalid message received"})
        assert ws.receive_json() == _text(LINES.system_trouble)
        ws.send_json({"type": "prompt", "voicePrompt": "Hello"})
        assert ws.receive_json() == _text("Hello")


@pytest.mark.parametrize(
    "raw", ['{"type": "brand-new"}', '{"type": "brand-new", "voicePrompt": 5}', '{"other": 1}']
)
def test_unknown_or_odd_types_never_crash(client: TestClient, sign: Sign, raw: str) -> None:
    with client.websocket_connect("/ws/relay", headers=sign(URL)) as ws:
        ws.send_text(raw)
        ws.send_json({"type": "prompt", "voicePrompt": "Hello"})
        reply = ws.receive_json()
        if reply != _text("Hello"):  # odd shapes get the bad-line prompt first
            assert reply == _text(LINES.bad_line)
            assert ws.receive_json() == _text("Hello")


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


def test_non_caller_frames_do_not_keep_a_call_alive(settings: Settings, sign: Sign) -> None:
    with (
        _timed_client(settings, relay_idle_seconds=0.3) as client,
        client.websocket_connect("/ws/relay", headers=sign(URL)) as ws,
    ):
        for _ in range(3):
            ws.send_json({"type": "info", "name": "x"})
        assert ws.receive_json() == _end("idle")


def test_call_time_limit_ends_an_active_call(settings: Settings, sign: Sign) -> None:
    with (
        _timed_client(settings, max_call_seconds=0.3, relay_idle_seconds=10) as client,
        client.websocket_connect("/ws/relay", headers=sign(URL)) as ws,
    ):
        for _ in range(100):  # an active caller: prompts keep the idle timer fresh
            ws.send_json({"type": "prompt", "voicePrompt": "Hi"})
            reply = ws.receive_json()
            if reply != _text("Hi"):
                break
            time.sleep(0.02)
        assert reply == _end("time_limit")
