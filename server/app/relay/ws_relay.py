"""ConversationRelay WebSocket. Walking skeleton: speaks each caller prompt back."""

import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.content import FixedLines
from app.infra.logging import log_event
from app.infra.twilio_signature import is_signed_handshake

logger = logging.getLogger(__name__)
router = APIRouter()

KNOWN_TYPES = frozenset({"setup", "prompt", "interrupt", "dtmf", "info", "error"})
POLICY_VIOLATION = 1008


class InboundMessage(BaseModel):
    model_config = ConfigDict(extra="ignore")

    type: str
    voice_prompt: str = Field(default="", alias="voicePrompt")
    last: bool = True


def reply_to(raw: str, lines: FixedLines) -> str | None:
    """Return the line to speak for one inbound message, or None to stay quiet."""
    try:
        message = InboundMessage.model_validate_json(raw)
    except ValidationError:
        log_event(logger, "relay.malformed", level=logging.WARNING)
        return lines.bad_line
    log_event(
        logger, "relay.message", type=message.type if message.type in KNOWN_TYPES else "unknown"
    )
    if message.type != "prompt" or not message.last:
        return None
    return message.voice_prompt.strip() or lines.bad_line


async def _speak(websocket: WebSocket, line: str) -> None:
    await websocket.send_json({"type": "text", "token": line, "last": True})


@router.websocket("/ws/relay")
async def relay(websocket: WebSocket) -> None:
    if not is_signed_handshake(websocket):
        log_event(logger, "relay.rejected", level=logging.WARNING)
        # Closing before accept makes the server answer the handshake with HTTP 403.
        await websocket.close(code=POLICY_VIOLATION)
        return
    await websocket.accept()
    lines: FixedLines = websocket.app.state.lines
    try:
        while True:
            frame = await websocket.receive()
            if frame["type"] == "websocket.disconnect":
                break
            try:
                line = reply_to(frame.get("text") or "", lines)
            except Exception:
                logger.exception("relay.handler_error")
                line = lines.system_trouble
            if line is not None:
                await _speak(websocket, line)
    except WebSocketDisconnect:
        pass
    log_event(logger, "relay.closed")
