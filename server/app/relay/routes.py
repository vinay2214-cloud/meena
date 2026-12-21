"""Signed Twilio webhooks. Nothing here can place a call."""

import json
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response

from app.content import FixedLines
from app.infra.logging import log_event
from app.infra.settings import Settings
from app.infra.twilio_signature import TwilioParams, require_twilio_signature
from app.relay.twiml import hangup_twiml, relay_twiml, say_and_hangup_twiml
from app.relay.ws_relay import END_REASONS

logger = logging.getLogger(__name__)
router = APIRouter()

SignedParams = Annotated[TwilioParams, Depends(require_twilio_signature)]


def _xml(twiml: str) -> Response:
    return Response(twiml, media_type="application/xml")


@router.post("/twiml")
async def twiml(request: Request, params: SignedParams) -> Response:
    settings: Settings = request.app.state.settings
    lines: FixedLines = request.app.state.lines
    log_event(logger, "twiml", call_sid=params.get("CallSid"), kill_switch=settings.kill_switch)
    if settings.kill_switch:
        return _xml(say_and_hangup_twiml(lines.demo_busy))
    return _xml(relay_twiml(settings.public_host, lines.disclosure))


@router.post("/connect-action")
async def connect_action(request: Request, params: SignedParams) -> Response:
    """Twilio calls this when the ConversationRelay session is over."""
    lines: FixedLines = request.app.state.lines
    status = params.get("SessionStatus")
    log_event(
        logger,
        "connect_action",
        call_sid=params.get("CallSid"),
        session_status=status,
        end_reason=_end_reason(params.get("HandoffData")),
        error_code=params.get("ErrorCode"),
    )
    if status == "failed":
        return _xml(say_and_hangup_twiml(lines.system_trouble))
    if status == "ended":
        # Only this server ends a session today (time limit or idle). The closing
        # line is spoken here, not over the socket, so the hang-up cannot cut it off.
        return _xml(say_and_hangup_twiml(lines.time_close))
    return _xml(hangup_twiml())


def _end_reason(handoff_data: str | None) -> str | None:
    """Our own reason code from HandoffData, for logs; anything else is dropped."""
    try:
        reason = json.loads(handoff_data or "{}").get("reason")
    except (ValueError, AttributeError):
        return None
    return reason if reason in END_REASONS else None
