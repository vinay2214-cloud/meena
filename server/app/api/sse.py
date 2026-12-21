"""Live event stream for the web console. Walking skeleton: heartbeat only."""

import asyncio
import re
from collections.abc import AsyncIterator

from fastapi import APIRouter, Request, Response
from sse_starlette import EventSourceResponse, ServerSentEvent
from starlette.background import BackgroundTask

from app.infra.errors import error_response
from app.infra.settings import Settings

HEARTBEAT_SECONDS = 15.0
CALL_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")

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


async def heartbeats(
    max_seconds: float, interval: float = HEARTBEAT_SECONDS
) -> AsyncIterator[ServerSentEvent]:
    """Yield SSE comments, which keep proxies open without adding a contract event type.

    Ends after max_seconds; the browser's EventSource reconnects on its own.
    """
    loop = asyncio.get_running_loop()
    deadline = loop.time() + max_seconds
    while True:
        yield ServerSentEvent(comment="heartbeat")
        remaining = deadline - loop.time()
        if remaining <= 0:
            return
        await asyncio.sleep(min(interval, remaining))


@router.get("/sse/calls/{call_id}")
async def call_events(call_id: str, request: Request) -> Response:
    if not CALL_ID.fullmatch(call_id):
        return error_response("NOT_FOUND", "No such call.", 404)
    settings: Settings = request.app.state.settings
    slots: ConnectionSlots = request.app.state.sse_slots
    if not slots.acquire():
        return error_response("RATE_LIMITED", "Too many live views. Try again shortly.", 429)
    # The background task runs on every end of the stream, including client disconnect.
    # ping=0: heartbeats() replaces the library's own ping.
    return EventSourceResponse(
        heartbeats(settings.sse_max_seconds),
        ping=0,
        background=BackgroundTask(slots.release),
    )
