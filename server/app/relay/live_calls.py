"""Calls in progress, by CallSid, so a dropped WebSocket can pick its call up again (issue #6).

In memory: works with a single server instance, like the event bus.
"""

import asyncio
from collections.abc import Callable, Mapping

from app.core.scenario import Scenario
from app.core.session import CallSession
from app.core.state_engine import EndReason

DEFAULT_SCENARIO = "S1"
# Twilio reconnects within seconds or not at all (docs/02 section 4).
RECONNECT_SECONDS = 10.0
WORDS_PER_SECOND = 2.5  # roughly how fast the voice speaks; Twilio does not report playback


def scenario_or_default(scenarios: Mapping[str, Scenario], scenario_id: str | None) -> Scenario:
    return scenarios.get(scenario_id or "", scenarios[DEFAULT_SCENARIO])


class LiveCall:
    """A session plus its clocks. They belong to the call, not to one connection."""

    def __init__(self, session: CallSession, *, now: float, max_seconds: float) -> None:
        self.session = session
        self.deadline = now + max_seconds
        self.speaking_until = now
        self.quiet_from = now  # silence is counted from here
        self.nudges = 0
        self.announced_listening = False
        self.turn_lost = False  # the connection dropped before Meena had answered
        self.handler: asyncio.Task[None] | None = None  # the connection serving this call
        self.expiry: asyncio.TimerHandle | None = None

    def spoke(self, text: str, now: float) -> None:
        length = len(text.split()) / WORDS_PER_SECOND
        self.speaking_until = max(now, self.speaking_until) + length
        self.announced_listening = False

    def caller_active(self, now: float) -> None:
        self.quiet_from = now
        self.nudges = 0


class LiveCalls:
    def __init__(self, new_session: Callable[[str, Scenario], CallSession]) -> None:
        self._new_session = new_session
        self._calls: dict[str, LiveCall] = {}

    async def attach(
        self, call_sid: str, scenario: Scenario, *, greeting: str, max_seconds: float
    ) -> tuple[LiveCall, bool]:
        """The call for this connection, and whether it was already in progress."""
        live = self._calls.get(call_sid) if call_sid else None
        resumed = live is not None
        if live is None:
            now = asyncio.get_running_loop().time()
            live = LiveCall(self._new_session(call_sid, scenario), now=now, max_seconds=max_seconds)
            live.session.start()
            live.spoke(greeting, now)
            live.quiet_from = live.speaking_until
            if call_sid:
                self._calls[call_sid] = live
        if live.expiry:
            live.expiry.cancel()
        old, live.handler = live.handler, None
        if old:  # a half-open connection must not act on the call any more
            old.cancel()
            await asyncio.wait({old})
        return live, resumed

    def detach(self, live: LiveCall, handler: asyncio.Task[None]) -> None:
        """The connection is gone. /connect-action or this timer finishes the call."""
        if live.handler is not handler:
            return  # another connection has taken over
        live.handler = None
        sid = live.session.call_id
        if sid not in self._calls:
            live.session.finish("caller_left")
            return
        loop = asyncio.get_running_loop()
        live.expiry = loop.call_later(RECONNECT_SECONDS, self.close, sid, "caller_left")

    def close(self, call_sid: str, end: EndReason) -> None:
        live = self._calls.pop(call_sid, None)
        if live is not None:
            if live.expiry:
                live.expiry.cancel()
            live.session.finish(end)
