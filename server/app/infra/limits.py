"""In-memory rate limits. Per app instance, never shared across calls or apps; fail closed."""

import time
from collections import deque
from collections.abc import Callable


class SlidingWindowLimiter:
    """Allow at most `limit` events per key in any rolling `window_seconds`."""

    def __init__(
        self,
        limit: int,
        window_seconds: float,
        clock: Callable[[], float] = time.monotonic,
        max_keys: int = 10_000,
    ) -> None:
        self.limit = limit
        self.window = window_seconds
        self.clock = clock
        self.max_keys = max_keys
        self._events: dict[str, deque[float]] = {}

    def allow(self, key: str) -> bool:
        now = self.clock()
        if key not in self._events and len(self._events) >= self.max_keys:
            self._forget_idle_keys(now)
            if len(self._events) >= self.max_keys:
                return False  # too many distinct clients: refuse, never forget early
        events = self._events.setdefault(key, deque())
        while events and events[0] <= now - self.window:
            events.popleft()
        if len(events) >= self.limit:
            return False
        events.append(now)
        return True

    def _forget_idle_keys(self, now: float) -> None:
        for key in [k for k, events in self._events.items() if events[-1] <= now - self.window]:
            del self._events[key]
