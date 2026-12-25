import asyncio
import io
import json
import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.sse import ConnectionSlots, stream
from app.infra.logging import JsonFormatter
from app.infra.settings import Settings
from app.infra.sse_bus import Subscription
from app.infra.stream_keys import key_matches, stream_key
from app.main import create_app
from tests.conftest import CALL_SID, IDENTITY
from tests.test_sse_bus import state

OTHER = "trainee_" + "9" * 16


def _app(settings: Settings, **update: object) -> FastAPI:
    app = create_app(settings.model_copy(update={"sse_max_seconds": 0.2, **update}))
    app.state.event_bus.register(CALL_SID, IDENTITY)
    return app


def _url(settings: Settings, identity: str = IDENTITY, call_sid: str = CALL_SID) -> str:
    return f"/sse/calls/{call_sid}?key={stream_key(settings.memory_key, identity)}"


def _events(text: str) -> list[tuple[int, dict[str, object]]]:
    out, event_id = [], 0
    for line in text.splitlines():
        if line.startswith("id: "):
            event_id = int(line[4:])
        elif line.startswith("data: "):
            out.append((event_id, json.loads(line[6:])))
    return out


def test_stream_key_is_an_hmac_of_the_identity(settings: Settings) -> None:
    key = stream_key(settings.memory_key, IDENTITY)
    assert len(key) == 64 and key != stream_key(settings.memory_key, OTHER)
    assert key_matches(settings.memory_key, IDENTITY, key)
    assert not key_matches(settings.memory_key, OTHER, key)
    assert not key_matches(settings.memory_key, IDENTITY, "é" * 64)


def test_owner_gets_buffered_events_in_order_as_contract_json(settings: Settings) -> None:
    app = _app(settings)
    for n in range(3):
        app.state.event_bus.publish(state(n))
    with TestClient(app) as client:
        response = client.get(_url(settings))
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = _events(response.text)
    assert [event_id for event_id, _ in events] == [1, 2, 3]
    assert [e["data"] for _, e in events] == [
        {"state": s} for s in ("disclosure", "listening", "thinking")
    ]
    assert ": heartbeat" in response.text
    assert app.state.sse_slots.active == 0  # freed when the stream closed


def test_reconnect_resumes_after_last_event_id(settings: Settings) -> None:
    app = _app(settings)
    for n in range(3):
        app.state.event_bus.publish(state(n))
    with TestClient(app) as client:
        response = client.get(_url(settings), headers={"Last-Event-ID": "2"})
    assert [event_id for event_id, _ in _events(response.text)] == [3]


@pytest.mark.parametrize(
    "path",
    [
        f"/sse/calls/{CALL_SID}?key=" + "0" * 64,  # wrong key
        f"/sse/calls/{CALL_SID}",  # no key
        "OTHER_IDENTITY",  # a real key, for another identity
        "UNKNOWN_CALL",  # a real key, for a call that was never registered
        "/sse/calls/CA" + "A" * 32 + "?key=K",  # malformed CallSid (upper case)
        "/sse/calls/demo-0001?key=K",
    ],
)
def test_every_refusal_is_the_same_404_and_takes_no_slot(settings: Settings, path: str) -> None:
    app = _app(settings, sse_max_connections=1)
    real = stream_key(settings.memory_key, IDENTITY)
    path = {
        "OTHER_IDENTITY": _url(settings, identity=OTHER),
        "UNKNOWN_CALL": _url(settings, call_sid="CA" + "5" * 32),
    }.get(path, path.replace("key=K", f"key={real}"))
    with TestClient(app) as client:
        response = client.get(path)
        assert response.status_code == 404
        assert response.json() == {"error": {"code": "NOT_FOUND", "message": "No such call."}}
        assert app.state.sse_slots.active == 0
        assert client.get(_url(settings)).status_code == 200  # the one slot is still free


def test_rejects_streams_over_the_cap(settings: Settings) -> None:
    app = _app(settings, sse_max_connections=1)
    with TestClient(app) as client:
        app.state.sse_slots.acquire()  # one stream already open
        response = client.get(_url(settings))
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "RATE_LIMITED"


def test_idle_stream_sends_heartbeats_and_stops_at_max_duration() -> None:
    async def collect() -> list[bytes]:
        sub = Subscription([], 10)
        return [event.encode() async for event in stream(sub, max_seconds=0.05, interval=0.01)]

    chunks = asyncio.run(collect())
    assert 2 <= len(chunks) <= 10
    assert all(chunk.startswith(b": heartbeat") for chunk in chunks)


def test_dropped_subscription_drains_then_ends() -> None:
    async def collect() -> list[bytes]:
        sub = Subscription([], 10)
        sub.queue.put_nowait((7, "{}"))
        sub.dropped = True
        return [event.encode() async for event in stream(sub, max_seconds=5, interval=5)]

    chunks = asyncio.run(collect())
    assert chunks[-1].startswith(b"id: 7")


def test_slots_count_up_to_the_limit() -> None:
    slots = ConnectionSlots(limit=2)
    assert slots.acquire() and slots.acquire()
    assert not slots.acquire()
    slots.release()
    assert slots.acquire()


def test_no_log_line_carries_the_key(settings: Settings) -> None:
    app = _app(settings)
    captured = io.StringIO()
    handler = logging.StreamHandler(captured)
    handler.setFormatter(JsonFormatter())
    logging.getLogger().addHandler(handler)  # after create_app, which resets handlers
    try:
        with TestClient(app) as client:
            token = client.get("/api/voice/token").json()
            client.get(_url(settings))
            client.get(f"/sse/calls/{CALL_SID}?key={token['stream_key']}")
            logging.getLogger("app.test").info("GET %s", _url(settings))
    finally:
        logging.getLogger().removeHandler(handler)
    output = captured.getvalue()
    assert output  # something was logged
    for secret in (stream_key(settings.memory_key, IDENTITY), token["stream_key"], token["token"]):
        assert secret not in output
