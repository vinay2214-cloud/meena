import logging

import pytest
from fastapi.testclient import TestClient

from app.content import FixedLines, load_fixed_lines
from app.relay import ws_relay
from tests.conftest import HOST, Sign

LINES = load_fixed_lines()
URL = f"wss://{HOST}/ws/relay"


def _text(token: str) -> dict[str, object]:
    return {"type": "text", "token": token, "last": True}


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


def test_handler_error_speaks_fallback(
    client: TestClient, sign: Sign, monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom(_raw: str, _lines: FixedLines) -> str | None:
        raise RuntimeError("boom")

    monkeypatch.setattr(ws_relay, "reply_to", boom)
    with client.websocket_connect("/ws/relay", headers=sign(URL)) as ws:
        ws.send_json({"type": "prompt", "voicePrompt": "Hi"})
        assert ws.receive_json() == _text(LINES.system_trouble)


def test_logs_carry_no_transcript(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO):
        ws_relay.reply_to('{"type":"prompt","voicePrompt":"secret words"}', LINES)
        ws_relay.reply_to('{"type":"secret words"}', LINES)
    assert len(caplog.records) == 2
    assert "secret words" not in str([vars(record) for record in caplog.records])
