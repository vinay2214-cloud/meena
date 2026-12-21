"""ConversationRelay WebSocket. Walking skeleton: speaks each caller prompt back."""

import asyncio
import json
import logging
from dataclasses import dataclass

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.content import FixedLines
from app.infra.logging import log_event
from app.infra.settings import Settings
from app.infra.twilio_signature import is_signed_handshake

logger = logging.getLogger(__name__)
router = APIRouter()

KNOWN_TYPES = frozenset({"setup", "prompt", "interrupt", "dtmf", "info", "error"})
CALLER_INPUT_TYPES = frozenset({"setup", "prompt", "dtmf"})
END_REASONS = frozenset({"time_limit", "idle"})
POLICY_VIOLATION = 1008
# After sending "end", how long to wait for Twilio to close the socket before closing it.
END_GRACE_SECONDS = 5.0


class InboundMessage(BaseModel):
    model_config = ConfigDict(extra="ignore")

    type: str
    voice_prompt: str = Field(default="", alias="voicePrompt")
    last: bool = True


@dataclass(frozen=True)
class Reply:
    line: str | None  # what to speak; None stays quiet
    caller_input: bool  # resets the idle timer


def reply_to(raw: str, lines: FixedLines) -> Reply:
    """Decide the response to one inbound message. Logs the message type, never its content."""
    try:
        message = InboundMessage.model_validate_json(raw)
    except ValidationError:
        log_event(logger, "relay.malformed", level=logging.WARNING)
        return Reply(lines.bad_line, caller_input=False)
    kind = message.type if message.type in KNOWN_TYPES else "unknown"
    log_event(logger, "relay.message", type=kind)
    caller_input = kind in CALLER_INPUT_TYPES
    if kind == "error":
        return Reply(lines.system_trouble, caller_input)
    if kind != "prompt" or not message.last:
        return Reply(None, caller_input)
    return Reply(message.voice_prompt.strip() or lines.bad_line, caller_input)


async def _speak(websocket: WebSocket, line: str) -> None:
    await websocket.send_json({"type": "text", "token": line, "last": True})


async def _end_session(websocket: WebSocket, reason: str) -> None:
    """Ask Twilio to end the session; /connect-action then speaks the closing line."""
    log_event(logger, "relay.end", reason=reason)
    await websocket.send_json({"type": "end", "handoffData": json.dumps({"reason": reason})})
    try:
        async with asyncio.timeout(END_GRACE_SECONDS):
            while (await websocket.receive())["type"] != "websocket.disconnect":
                pass
    except TimeoutError:
        await websocket.close()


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
    loop = asyncio.get_running_loop()
    call_deadline = loop.time() + settings.max_call_seconds
    idle_deadline = loop.time() + settings.relay_idle_seconds
    try:
        while True:
            try:
                async with asyncio.timeout_at(min(call_deadline, idle_deadline)):
                    frame = await websocket.receive()
            except TimeoutError:
                reason = "time_limit" if loop.time() >= call_deadline else "idle"
                await _end_session(websocket, reason)
                break
            if frame["type"] == "websocket.disconnect":
                break
            try:
                reply = reply_to(frame.get("text") or "", lines)
            except Exception:
                logger.exception("relay.handler_error")
                reply = Reply(lines.system_trouble, caller_input=False)
            if reply.caller_input:
                idle_deadline = loop.time() + settings.relay_idle_seconds
            if reply.line is not None:
                await _speak(websocket, reply.line)
    except WebSocketDisconnect:
        pass
    log_event(logger, "relay.closed")
