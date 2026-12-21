import asyncio

import pytest
from fastapi.testclient import TestClient

from app.api.sse import ConnectionSlots, heartbeats
from app.infra.settings import Settings
from app.main import create_app


def test_heartbeat_is_a_comment_and_stops_at_max_duration() -> None:
    async def collect() -> list[bytes]:
        return [event.encode() async for event in heartbeats(max_seconds=0.05, interval=0.01)]

    chunks = asyncio.run(collect())
    assert 2 <= len(chunks) <= 10
    assert all(chunk.startswith(b": heartbeat") for chunk in chunks)


def test_stream_closes_after_max_duration_and_frees_its_slot(settings: Settings) -> None:
    app = create_app(settings.model_copy(update={"sse_max_seconds": 0.05}))
    with TestClient(app) as client:
        response = client.get("/sse/calls/demo-0001")
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        assert ": heartbeat" in response.text
    assert app.state.sse_slots.active == 0


@pytest.mark.parametrize("call_id", ["a" * 65, "bad.id", "x%20y", "%2e%2e"])
def test_rejects_malformed_call_ids(client: TestClient, call_id: str) -> None:
    response = client.get(f"/sse/calls/{call_id}")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_rejects_streams_over_the_cap(settings: Settings) -> None:
    app = create_app(settings.model_copy(update={"sse_max_connections": 1}))
    with TestClient(app) as client:
        app.state.sse_slots.acquire()  # one stream already open
        response = client.get("/sse/calls/demo-0001")
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "RATE_LIMITED"


def test_slots_count_up_to_the_limit() -> None:
    slots = ConnectionSlots(limit=2)
    assert slots.acquire() and slots.acquire()
    assert not slots.acquire()
    slots.release()
    assert slots.acquire()
