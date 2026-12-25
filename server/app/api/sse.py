"""Live event stream for the web console: GET /sse/calls/{CallSid}?key={stream_key}."""

import asyncio
from collections.abc import AsyncIterator

from fastapi import APIRouter, Request, Response
from sse_starlette import EventSourceResponse, ServerSentEvent
from starlette.background import BackgroundTask

from app.infra.errors import error_response
from app.infra.settings import Settings
from app.infra.sse_bus import CALL_SID, EventBus, Subscription
from app.infra.stream_keys import key_matches

HEARTBEAT_SECONDS = 15.0

router = APIRouter()


class ConnectionSlots:
    """Counts open streams for one app instance; nothing is shared across apps."""

    def __init__(self, limit: int) -> None:
        self.limit = limit
        self.active = 0

    def acquire(self) -> bool:
        if self.active >= self.limit:
            return False
        self.active += 1
        return True

    def release(self) -> None:
        self.active = max(0, self.active - 1)


async def stream(
    sub: Subscription, max_seconds: float, interval: float = HEARTBEAT_SECONDS
) -> AsyncIterator[ServerSentEvent]:
    """Buffered events, then live ones, with heartbeat comments while idle.

    Heartbeats are SSE comments, so they add no contract event type. Ends after
    max_seconds or when the subscription is dropped; the browser's EventSource reconnects.
    """
    loop = asyncio.get_running_loop()
    deadline = loop.time() + max_seconds
    for event_id, data in sub.backlog:
        yield ServerSentEvent(data=data, id=str(event_id))
    yield ServerSentEvent(comment="heartbeat")
    while True:
        remaining = deadline - loop.time()
        if remaining <= 0 or (sub.dropped and sub.queue.empty()):
            return
        try:
            async with asyncio.timeout(min(interval, remaining)):
                event_id, data = await sub.queue.get()
        except TimeoutError:
            yield ServerSentEvent(comment="heartbeat")
            continue
        yield ServerSentEvent(data=data, id=str(event_id))


def _not_found() -> Response:
    # One body for every refusal, so a stream's existence is not revealed.
    return error_response("NOT_FOUND", "No such call.", 404)


def _last_event_id(request: Request) -> int:
    raw = request.headers.get("last-event-id", "")
    return int(raw) if raw.isdigit() and len(raw) < 10 else 0


@router.get("/sse/calls/{call_id}")
async def call_events(call_id: str, request: Request, key: str = "") -> Response:
    settings: Settings = request.app.state.settings
    bus: EventBus = request.app.state.event_bus
    owner = bus.owner(call_id) if CALL_SID.fullmatch(call_id) else None
    # Authorise before taking a slot, so refused requests cannot fill the cap.
    if owner is None or not key_matches(settings.memory_key, owner, key):
        return _not_found()
    slots: ConnectionSlots = request.app.state.sse_slots
    if not slots.acquire():
        return error_response("RATE_LIMITED", "Too many live views. Try again shortly.", 429)
    sub = bus.subscribe(call_id, _last_event_id(request))
    if sub is None:  # unreachable while single-threaded; kept as a guard
        slots.release()
        return _not_found()

    def close() -> None:
        bus.unsubscribe(call_id, sub)
        slots.release()

    # The background task runs on every end of the stream, including client disconnect.
    # ping=0: stream() sends its own heartbeats.
    return EventSourceResponse(
        stream(sub, settings.sse_max_seconds), ping=0, background=BackgroundTask(close)
    )
