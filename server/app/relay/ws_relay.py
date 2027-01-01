"""ConversationRelay WebSocket: carries one call between Twilio and its CallSession.

Speaks what the session yields, reports interruptions to it, and watches the clocks: silence,
the call's time limit, and reconnects. The caller's words are never logged or spoken back.
"""

import asyncio
import json
import logging
import re
from collections.abc import Mapping
from contextlib import aclosing
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.content import FixedLines
from app.core.scenario import Scenario
from app.core.state_engine import EndReason
from app.infra.logging import log_event
from app.infra.settings import Settings
from app.infra.sse_bus import CALL_SID
from app.infra.twilio_signature import is_signed_handshake
from app.relay.live_calls import LiveCall, LiveCalls, scenario_or_default
from app.relay.twiml import greeting

logger = logging.getLogger(__name__)
router = APIRouter()

KNOWN_TYPES = frozenset({"setup", "prompt", "interrupt", "dtmf", "info", "error"})
POLICY_VIOLATION = 1008
PAUSE_DIGIT = "0"
# Silence before each nudge (docs/02 section 4); relay_idle_seconds then closes the call.
NUDGE_AFTER_SECONDS = (6.0, 12.0)
# After sending "end", how long to wait for Twilio to close the socket before closing it.
END_GRACE_SECONDS = 5.0
# A peer that stops reading must not hold the handler past its deadlines.
SEND_TIMEOUT_SECONDS = 5.0


class SendTimeoutError(Exception):
    """The peer did not take a frame in time; the handler gives up on the socket."""


class InboundMessage(BaseModel):
    model_config = ConfigDict(extra="ignore")

    type: str
    call_sid: str = Field(default="", alias="callSid")
    custom_parameters: dict[str, Any] = Field(default={}, alias="customParameters")
    voice_prompt: str = Field(default="", alias="voicePrompt")
    last: bool = True
    digit: str = ""
    heard: str = Field(default="", alias="utteranceUntilInterrupt")
    heard_ms: int = Field(default=0, alias="durationUntilInterruptMs")
    description: str = ""

    def error_code(self) -> int | None:
        """Twilio puts the code inside free text, which is not logged: it can quote our words."""
        found = re.search(r"\b[1-6]\d{4}\b", self.description)
        return int(found[0]) if found else None


def parse(raw: str) -> InboundMessage | None:
    """None for a frame we cannot read. Logs the message type, never its content."""
    try:
        message = InboundMessage.model_validate_json(raw)
    except ValidationError:
        log_event(logger, "relay.malformed", level=logging.WARNING)
        return None
    kind = message.type if message.type in KNOWN_TYPES else "unknown"
    log_event(logger, "relay.message", type=kind)
    return message


async def _send(websocket: WebSocket, payload: dict[str, object]) -> None:
    try:
        async with asyncio.timeout(SEND_TIMEOUT_SECONDS):
            await websocket.send_json(payload)
    except TimeoutError as stalled:
        log_event(logger, "relay.send_timeout", level=logging.WARNING, type=payload.get("type"))
        raise SendTimeoutError from stalled


async def _speak(websocket: WebSocket, line: str) -> None:
    await _send(websocket, {"type": "text", "token": line, "last": True})


async def _end_session(websocket: WebSocket, reason: str) -> None:
    """Ask Twilio to end the session; /connect-action then speaks the closing line."""
    log_event(logger, "relay.end", reason=reason)
    await _send(websocket, {"type": "end", "handoffData": json.dumps({"reason": reason})})
    try:
        async with asyncio.timeout(END_GRACE_SECONDS):
            while (await websocket.receive())["type"] != "websocket.disconnect":
                pass
    except TimeoutError:
        try:
            async with asyncio.timeout(SEND_TIMEOUT_SECONDS):
                await websocket.close()
        except TimeoutError as stalled:
            raise SendTimeoutError from stalled


class Connection:
    """One WebSocket serving a call. The call itself outlives it."""

    def __init__(
        self, websocket: WebSocket, live: LiveCall, lines: FixedLines, idle_seconds: float
    ) -> None:
        self._ws = websocket
        self._live = live
        self._session = live.session
        self._lines = lines
        self._idle = idle_seconds
        self._turn: asyncio.Task[None] | None = None
        self._now = asyncio.get_running_loop().time

    async def run(self, first: InboundMessage | None, *, resumed: bool) -> None:
        receive: asyncio.Future[Any] | None = None
        try:
            if resumed and self._live.turn_lost:
                await self._say(self._lines.bad_line, "reconnect")  # "can you say that again?"
            self._live.turn_lost = False
            end = await self._handle(first)
            while end is None:
                receive = receive or asyncio.ensure_future(self._ws.receive())
                waiting = {receive, self._turn} if self._turn else {receive}
                timeout = max(0.0, self._next_wake() - self._now())
                await asyncio.wait(waiting, timeout=timeout, return_when=asyncio.FIRST_COMPLETED)
                if self._turn and self._turn.done():
                    await self._turn_done()
                if receive.done():
                    frame, receive = receive.result(), None
                    if frame["type"] == "websocket.disconnect":
                        return
                    end = await self._handle(parse(frame.get("text") or ""))
                end = end or await self._tick()
            await self._cancel_turn()
            self._session.finish(end)
            if receive:
                receive.cancel()
                await asyncio.wait({receive})
                if not receive.cancelled():
                    return  # the caller hung up at the same moment
            await _end_session(self._ws, end)
        finally:
            self._live.turn_lost = self._turn is not None
            await self._cancel_turn()
            if receive and not receive.done():
                receive.cancel()

    async def _handle(self, message: InboundMessage | None) -> EndReason | None:
        """React to one frame. Returns a reason if the call must end now."""
        if message is None:
            await self._say(self._lines.bad_line, "malformed")
        elif message.type == "error":
            await self._say(self._lines.system_trouble, "twilio_error", code=message.error_code())
        elif message.type == "dtmf" and message.digit == PAUSE_DIGIT:
            return "pause"
        elif message.type == "interrupt":
            now = self._now()
            if self._turn or self._live.speaking_until > now:
                self._live.speaking_until = self._live.quiet_from = now
            await self._cancel_turn()
            self._session.interrupted(message.heard, message.heard_ms)
        elif message.type == "prompt":
            words = message.voice_prompt.strip()
            if words:
                self._live.caller_active(self._now())
            if not message.last or self._session.ended:
                return None
            if not words:
                await self._say(self._lines.bad_line, "blank_prompt")
                return None
            await self._cancel_turn()
            self._turn = asyncio.create_task(self._answer(words))
        return None

    async def _answer(self, words: str) -> None:
        spoke = False
        async with aclosing(self._session.turn(words)) as speeches:
            async for speech in speeches:
                token = {"type": "text", "token": f"{speech.text} ", "last": False}
                await _send(self._ws, token)
                self._live.spoke(speech.text, self._now())
                spoke = True
        if spoke:
            await _speak(self._ws, "")  # closes the talk cycle

    async def _turn_done(self) -> None:
        turn, self._turn = self._turn, None
        self._live.quiet_from = max(self._now(), self._live.speaking_until)
        try:
            if turn:
                turn.result()
        except (WebSocketDisconnect, SendTimeoutError):
            raise
        except Exception:
            logger.exception("relay.handler_error")
            await self._say(self._lines.system_trouble, "handler_error")

    async def _say(self, line: str, reason: str, code: int | None = None) -> None:
        """A fixed line, unless Meena is already answering."""
        if self._turn is None and self._session.ended is None:
            log_event(logger, "relay.fixed_line", reason=reason, code=code)
            await _speak(self._ws, line)
            self._live.spoke(line, self._now())

    async def _cancel_turn(self) -> None:
        turn, self._turn = self._turn, None
        if turn:
            turn.cancel()
            await asyncio.wait({turn})

    def _next_wake(self) -> float:
        live, times = self._live, [self._live.deadline]
        if self._turn is None:
            times.append(live.quiet_from + self._idle)
            if live.nudges < len(NUDGE_AFTER_SECONDS):
                times.append(live.quiet_from + NUDGE_AFTER_SECONDS[live.nudges])
            if self._session.ended or not live.announced_listening:
                times.append(live.speaking_until)
        return min(times)

    async def _tick(self) -> EndReason | None:
        """Do what is due now. Returns a reason if the call must end."""
        live, now = self._live, self._now()
        if now >= live.deadline:
            return "time_limit"
        if self._turn is not None:
            return None
        if now >= live.speaking_until:
            if self._session.ended:
                return self._session.ended  # only now, so that her goodbye is not cut off
            if not live.announced_listening:
                live.announced_listening = True
                self._session.listening()
        quiet = now - live.quiet_from
        if quiet >= self._idle:
            return "idle"
        if live.nudges < len(NUDGE_AFTER_SECONDS) and quiet >= NUDGE_AFTER_SECONDS[live.nudges]:
            live.nudges += 1
            await self._say(
                self._lines.nudge_1 if live.nudges == 1 else self._lines.nudge_2, "silence"
            )
        return None


@router.websocket("/ws/relay")
async def relay(websocket: WebSocket) -> None:
    if not is_signed_handshake(websocket):
        log_event(logger, "relay.rejected", level=logging.WARNING)
        # Closing before accept makes the server answer the handshake with HTTP 403.
        await websocket.close(code=POLICY_VIOLATION)
        return
    await websocket.accept()
    settings: Settings = websocket.app.state.settings
    lines: FixedLines = websocket.app.state.lines
    calls: LiveCalls = websocket.app.state.live_calls
    scenarios: Mapping[str, Scenario] = websocket.app.state.scenarios
    try:
        try:
            async with asyncio.timeout(settings.relay_idle_seconds):
                frame = await websocket.receive()
        except TimeoutError:
            await _end_session(websocket, "idle")
            return
        if frame["type"] == "websocket.disconnect":
            return
        # Twilio sends setup first. Without one the call still works, but cannot be resumed.
        first = parse(frame.get("text") or "")
        setup = first if first and first.type == "setup" else InboundMessage(type="setup")
        scenario = scenario_or_default(scenarios, str(setup.custom_parameters.get("scenario")))
        live, resumed = await calls.attach(
            setup.call_sid if CALL_SID.fullmatch(setup.call_sid) else "",
            scenario,
            greeting=greeting(lines, scenario),
            max_seconds=settings.max_call_seconds,
        )
        connection = Connection(websocket, live, lines, settings.relay_idle_seconds)
        # Our own task, so that a newer connection can stop it without touching the web server's.
        live.handler = handler = asyncio.create_task(connection.run(first, resumed=resumed))
        try:
            await handler
        except asyncio.CancelledError:
            if live.handler is handler:
                raise  # the server is stopping; otherwise the call moved to a newer connection
        finally:
            calls.detach(live, handler)
    except (WebSocketDisconnect, SendTimeoutError):
        pass
    log_event(logger, "relay.closed")
