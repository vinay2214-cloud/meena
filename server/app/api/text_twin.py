"""The text version of a practice call: the same CallSession over a plain WebSocket, no Twilio.

POST /api/text/session gives a random session id, which opens WS /ws/text/{id} once. What is
typed is never logged. The kill switch does not close this: its message sends people here.
"""

import asyncio
import json
import logging
import re
import secrets
from collections.abc import Callable
from contextlib import aclosing
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from fastapi import APIRouter, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from app.content import FixedLines
from app.contracts_models import (
    SSE_EVENT,
    USER_FRAME,
    SseEvent,
    TextSessionRequest,
    TextSessionResponse,
    UserFrame,
)
from app.core.scenario import Scenario
from app.core.session import CallSession
from app.core.state_engine import EndReason
from app.infra.browser_id import valid_or_new
from app.infra.budget import Budget
from app.infra.errors import error_response
from app.infra.limits import SlidingWindowLimiter
from app.infra.logging import log_event
from app.infra.settings import Settings

OPEN_WITHIN_SECONDS = 300.0
MAX_WAITING = 200  # sessions created but not opened yet
MAX_OPEN = 20
IDLE_SECONDS = 180.0  # people type more slowly than they speak
MAX_SECONDS = 900.0
FRAMES_PER_MINUTE = 30
MAX_FRAME_CHARS = 8_000  # 500 characters, each escaped as two \uXXXX, and the frame around them
MAX_BODY_BYTES = 1_000
SEND_TIMEOUT_SECONDS = 5.0
POLICY_VIOLATION = 1008
SESSION_ID = re.compile(r"txt_[0-9a-f]{32}")

UNREADABLE = "That message could not be read. Please try again."
TOO_FAST = "Too many messages. Please start again in a minute."
BROKEN = "Something went wrong. Please try that again."

NewSession = Callable[[str, Scenario, Callable[[SseEvent], object]], CallSession]

logger = logging.getLogger(__name__)
router = APIRouter()


class TextSessions:
    """Sessions waiting for their socket, and how many are open. In memory, one instance."""

    def __init__(self, new_session: NewSession) -> None:
        self.new_session = new_session
        self.open = 0
        self._waiting: dict[str, tuple[Scenario, float]] = {}

    def create(self, scenario: Scenario, now: float) -> str | None:
        """None when too many are waiting."""
        self._waiting = {k: v for k, v in self._waiting.items() if v[1] > now}
        if len(self._waiting) >= MAX_WAITING:
            return None
        session_id = f"txt_{secrets.token_hex(16)}"
        self._waiting[session_id] = (scenario, now + OPEN_WITHIN_SECONDS)
        return session_id

    def take(self, session_id: str, now: float) -> Scenario | None:
        """Each id opens one socket, once."""
        scenario, expires = self._waiting.pop(session_id, (None, 0.0))
        return scenario if expires > now else None


async def _short_body(request: Request) -> bytes:
    """Stops reading once it is too long to be valid: anyone can post here."""
    body = b""
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_BODY_BYTES:
            return b""
    return body


@router.post("/api/text/session")
async def create_text_session(request: Request) -> Response:
    state = request.app.state
    settings: Settings = state.settings
    lines: FixedLines = state.lines
    budget: Budget = state.budget
    if budget.exhausted():
        log_event(logger, "text_session.budget_exhausted", level=logging.WARNING)
        return error_response("BUDGET_EXHAUSTED", lines.demo_busy, 503)
    limiter: SlidingWindowLimiter = state.text_limiter
    if not limiter.allow(request.client.host if request.client else "unknown"):
        log_event(logger, "text_session.rate_limited", level=logging.WARNING)
        return error_response("RATE_LIMITED", "Too many sessions from here. Try again later.", 429)
    try:
        wanted = TextSessionRequest.model_validate_json(await _short_body(request))
    except ValidationError:
        wanted = None
    scenario = state.scenarios.get(wanted.scenario_id) if wanted else None
    if scenario is None:
        return error_response("INVALID_REQUEST", "Unknown scenario or language.", 400)
    sessions: TextSessions = state.text_sessions
    session_id = sessions.create(scenario, asyncio.get_running_loop().time())
    if session_id is None:
        return error_response("RATE_LIMITED", "Too many sessions just now. Try again soon.", 429)
    body = TextSessionResponse(
        session_id=session_id,
        expires_at=datetime.now(UTC) + timedelta(seconds=OPEN_WITHIN_SECONDS),
        disclosure=lines.disclosure,
        browser_id=valid_or_new(settings.memory_key, request.headers.get("x-browser-id")),
    )
    log_event(logger, "text_session.created", scenario=scenario.id)  # never the id: it is a key
    return JSONResponse(body.model_dump(mode="json"), headers={"Cache-Control": "no-store"})


class TextChat:
    """One socket and its session. Everything sent goes through one queue, in order."""

    def __init__(self, websocket: WebSocket, session_id: str, scenario: Scenario) -> None:
        self._ws = websocket
        self._outbox = asyncio.Queue[str | None]()  # None: all sent, stop
        sessions: TextSessions = websocket.app.state.text_sessions
        self._session = sessions.new_session(session_id, scenario, self._emit)
        self._limiter = SlidingWindowLimiter(FRAMES_PER_MINUTE, 60)
        self._now = asyncio.get_running_loop().time
        self._turn: asyncio.Task[None] | None = None
        self._heard: list[str] = []  # of the reply in progress: shown, so read
        self._turn_started = 0.0

    def _emit(self, event: SseEvent) -> None:
        self._outbox.put_nowait(SSE_EVENT.dump_json(event).decode())

    def _error(self, code: str, message: str, *, fatal: bool = False) -> None:
        log_event(logger, "text.error", level=logging.WARNING, code=code, fatal=fatal)
        data = {"code": code, "message": message, "fatal": fatal}
        self._outbox.put_nowait(json.dumps({"v": 1, "type": "error", "data": data}))

    async def run(self) -> None:
        sender = asyncio.create_task(self._send_all())
        receive: asyncio.Future[Any] | None = None
        end: EndReason | Literal["refused"] | None = None
        try:
            self._session.start()
            self._session.listening()
            deadline = self._now() + MAX_SECONDS
            quiet_from = self._now()
            while end is None:
                receive = receive or asyncio.ensure_future(self._ws.receive())
                waiting = {receive, sender} | ({self._turn} if self._turn else set())
                wake = deadline if self._turn else min(deadline, quiet_from + IDLE_SECONDS)
                timeout = max(0.0, wake - self._now())
                await asyncio.wait(waiting, timeout=timeout, return_when=asyncio.FIRST_COMPLETED)
                if sender.done():
                    return  # the browser is gone, or has stopped reading
                if self._turn and self._turn.done():
                    end, quiet_from = self._turn_done(), self._now()
                elif receive.done():
                    frame, receive = receive.result(), None
                    if frame["type"] == "websocket.disconnect":
                        return
                    end = await self._handle(frame.get("text") or "")
                    quiet_from = self._now()
                elif self._now() >= wake:
                    end = "time_limit" if wake == deadline else "idle"
            await self._cancel_turn()
            if end != "refused":
                self._session.finish(end)
            self._outbox.put_nowait(None)
            await sender
            await self._ws.close()
        finally:
            await self._cancel_turn()
            self._session.finish("caller_left")  # keeps an earlier reason
            for task in (sender, receive):
                if task:
                    task.cancel()
            await asyncio.wait({task for task in (sender, receive) if task})

    async def _handle(self, raw: str) -> EndReason | Literal["refused"] | None:
        """React to one frame. Returns a reason if the session must end now."""
        if not self._limiter.allow("frames"):
            self._error("RATE_LIMITED", TOO_FAST, fatal=True)
            return "refused"
        frame = _parse(raw)
        if frame is None:
            self._error("INVALID_REQUEST", UNREADABLE)
        elif frame.type == "user.pause":
            return "pause"
        elif frame.type == "user.end":
            return "caller_left"
        else:
            if self._turn:
                shown, shown_for = " ".join(self._heard), self._now() - self._turn_started
                await self._cancel_turn()
                self._session.interrupted(shown, round(shown_for * 1000))
            self._heard, self._turn_started = [], self._now()
            self._turn = asyncio.create_task(self._answer(frame.data.text.strip()))
        return None

    async def _answer(self, words: str) -> None:
        async with aclosing(self._session.turn(words)) as speeches:
            async for speech in speeches:  # the session has already shown each one as an event
                if speech.kind == "reply":
                    self._heard.append(speech.text)

    def _turn_done(self) -> EndReason | None:
        turn, self._turn = self._turn, None
        if turn and (crash := turn.exception()):
            logger.error("text.turn_error", exc_info=crash)
            self._error("INTERNAL", BROKEN)
        if self._session.ended is None:
            self._session.listening()
        return self._session.ended

    async def _cancel_turn(self) -> None:
        turn, self._turn = self._turn, None
        if turn:
            turn.cancel()
            await asyncio.wait({turn})

    async def _send_all(self) -> None:
        while (item := await self._outbox.get()) is not None:
            try:
                async with asyncio.timeout(SEND_TIMEOUT_SECONDS):
                    await self._ws.send_text(item)
            except (TimeoutError, WebSocketDisconnect, RuntimeError):
                return  # run() sees this and stops


def _parse(raw: str) -> UserFrame | None:
    """None for a frame outside the contract, or only spaces. Never logs what it held."""
    try:
        frame = USER_FRAME.validate_json(raw if len(raw) <= MAX_FRAME_CHARS else "")
    except ValidationError:
        return None
    return frame if frame.type != "user.message" or frame.data.text.strip() else None


@router.websocket("/ws/text/{session_id}")
async def text_chat(websocket: WebSocket, session_id: str) -> None:
    state = websocket.app.state
    settings: Settings = state.settings
    sessions: TextSessions = state.text_sessions
    scenario = None
    # CORS does not cover WebSockets, so the origin is checked here, before the id is used up.
    if websocket.headers.get("origin") in settings.web_origins and sessions.open < MAX_OPEN:
        scenario = sessions.take(session_id, asyncio.get_running_loop().time())
    if scenario is None:
        log_event(logger, "text.rejected", level=logging.WARNING)
        await websocket.close(code=POLICY_VIOLATION)  # before accept: answered with HTTP 403
        return
    sessions.open += 1
    try:
        await websocket.accept()
        await TextChat(websocket, session_id, scenario).run()
    except (WebSocketDisconnect, RuntimeError):
        log_event(logger, "text.dropped")
    finally:
        sessions.open -= 1
