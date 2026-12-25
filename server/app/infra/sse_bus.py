"""Per-call event buffer and fan-out for the live console.

One bus per app instance, in memory: streams work with a single server instance only.
Every event is buffered with an increasing id, so a browser that connects late, or
reconnects with Last-Event-ID, gets what it missed in order before the live events.
"""

import asyncio
import re
import time
from collections import OrderedDict, deque
from collections.abc import Callable
from dataclasses import dataclass, field

from app.contracts_models import SSE_EVENT, SseEvent

CALL_SID = re.compile(r"CA[0-9a-f]{32}")
BUFFER_EVENTS = 500
QUEUE_EVENTS = 1000
MAX_CALLS = 200
CALL_TTL_SECONDS = 1800.0

Item = tuple[int, str]  # (event id, contract JSON)


class Subscription:
    def __init__(self, backlog: list[Item], queue_size: int) -> None:
        self.backlog = backlog
        self.queue: asyncio.Queue[Item] = asyncio.Queue(queue_size)
        # Set when the subscriber falls behind or its call is dropped. The stream drains
        # what it has, then ends; the browser reconnects with Last-Event-ID.
        self.dropped = False


@dataclass(eq=False)
class _Call:
    owner: str
    created: float
    events: deque[Item]
    next_id: int = 1
    subscribers: set[Subscription] = field(default_factory=set)

    def drop_subscribers(self) -> None:
        for sub in self.subscribers:
            sub.dropped = True
        self.subscribers.clear()


class EventBus:
    def __init__(
        self,
        *,
        clock: Callable[[], float] = time.monotonic,
        max_calls: int = MAX_CALLS,
        ttl_seconds: float = CALL_TTL_SECONDS,
        buffer_events: int = BUFFER_EVENTS,
        queue_events: int = QUEUE_EVENTS,
    ) -> None:
        self._clock = clock
        self._max_calls = max_calls
        self._ttl = ttl_seconds
        self._buffer = buffer_events
        self._queue = queue_events
        self._calls: OrderedDict[str, _Call] = OrderedDict()

    def register(self, call_sid: str, owner: str) -> bool:
        """Record who started the call. The first owner wins; returns False on a clash."""
        self._prune()
        existing = self._calls.get(call_sid)
        if existing is not None:
            return existing.owner == owner
        while len(self._calls) >= self._max_calls:
            self._calls.popitem(last=False)[1].drop_subscribers()
        self._calls[call_sid] = _Call(owner, self._clock(), deque(maxlen=self._buffer))
        return True

    def owner(self, call_sid: str) -> str | None:
        call = self._live(call_sid)
        return call.owner if call else None

    def publish(self, event: SseEvent) -> bool:
        call = self._live(event.call_id)
        if call is None:
            return False
        item = (call.next_id, SSE_EVENT.dump_json(event).decode())
        call.next_id += 1
        call.events.append(item)
        for sub in list(call.subscribers):
            try:
                sub.queue.put_nowait(item)
            except asyncio.QueueFull:
                sub.dropped = True
                call.subscribers.discard(sub)
        return True

    def subscribe(self, call_sid: str, after_id: int = 0) -> Subscription | None:
        call = self._live(call_sid)
        if call is None:
            return None
        # Snapshot and subscribe in one synchronous step: nothing can be published between.
        sub = Subscription([item for item in call.events if item[0] > after_id], self._queue)
        call.subscribers.add(sub)
        return sub

    def unsubscribe(self, call_sid: str, sub: Subscription) -> None:
        call = self._calls.get(call_sid)
        if call is not None:
            call.subscribers.discard(sub)

    def _live(self, call_sid: str) -> _Call | None:
        call = self._calls.get(call_sid)
        if call is None or self._clock() - call.created > self._ttl:
            return None
        return call

    def _prune(self) -> None:
        now = self._clock()
        for call_sid in [sid for sid, c in self._calls.items() if now - c.created > self._ttl]:
            self._calls.pop(call_sid).drop_subscribers()
