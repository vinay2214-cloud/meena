"""Live event stream for the web console. Walking skeleton: heartbeat only."""

import asyncio
from collections.abc import AsyncIterator

from fastapi import APIRouter
from sse_starlette import EventSourceResponse, ServerSentEvent

HEARTBEAT_SECONDS = 15.0

router = APIRouter()


async def heartbeats(interval: float = HEARTBEAT_SECONDS) -> AsyncIterator[ServerSentEvent]:
    """Yield SSE comments, which keep proxies open without adding a contract event type."""
    while True:
        yield ServerSentEvent(comment="heartbeat")
        await asyncio.sleep(interval)


@router.get("/sse/calls/{call_id}")
async def call_events(call_id: str) -> EventSourceResponse:
    # ping=0: heartbeats() replaces the library's own ping.
    return EventSourceResponse(heartbeats(), ping=0)
