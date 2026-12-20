"""Signed Twilio webhooks. Nothing here can place a call."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response

from app.content import FixedLines
from app.infra.logging import log_event
from app.infra.settings import Settings
from app.infra.twilio_signature import TwilioParams, require_twilio_signature
from app.relay.twiml import hangup_twiml, relay_twiml, say_and_hangup_twiml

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
        error_code=params.get("ErrorCode"),
    )
    if status == "failed":
        return _xml(say_and_hangup_twiml(lines.system_trouble))
    return _xml(hangup_twiml())
