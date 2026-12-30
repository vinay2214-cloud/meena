"""Signed Twilio webhooks. Nothing here can place a call."""

import json
import logging
import re
from typing import Annotated, get_args

from fastapi import APIRouter, Depends, Request, Response

from app.content import FixedLines
from app.core.session import closing_line
from app.core.state_engine import EndReason
from app.infra.budget import Budget
from app.infra.logging import log_event
from app.infra.settings import Settings
from app.infra.sse_bus import CALL_SID, EventBus
from app.infra.twilio_signature import TwilioParams, require_twilio_signature
from app.relay.live_calls import LiveCalls, scenario_or_default
from app.relay.twiml import hangup_twiml, relay_twiml, say_and_hangup_twiml

logger = logging.getLogger(__name__)
router = APIRouter()

# The signature check is a dependency, so it runs before any handler body below.
SignedParams = Annotated[TwilioParams, Depends(require_twilio_signature)]
BROWSER_CALLER = re.compile(r"client:(trainee_[0-9a-f]{16})")


def _xml(twiml: str) -> Response:
    return Response(twiml, media_type="application/xml")


@router.post("/twiml")
async def twiml(request: Request, params: SignedParams) -> Response:
    settings: Settings = request.app.state.settings
    lines: FixedLines = request.app.state.lines
    budget: Budget = request.app.state.budget
    refused = settings.kill_switch or budget.exhausted()
    registered = not refused and _register_browser_call(request.app.state.event_bus, params)
    # Never log From: on a phone call it is a phone number.
    log_event(
        logger,
        "twiml",
        call_sid=params.get("CallSid"),
        kill_switch=settings.kill_switch,
        refused=refused,
        stream_registered=registered,
    )
    if refused:
        return _xml(say_and_hangup_twiml(lines.demo_busy))
    scenario = scenario_or_default(request.app.state.scenarios, params.get("scenario"))
    return _xml(relay_twiml(settings.public_host, lines, scenario))


def _register_browser_call(bus: EventBus, params: TwilioParams) -> bool:
    """Record CallSid -> identity for a browser call, so only its token opens the stream.

    Phone calls (From is a number) get no stream.
    """
    caller = BROWSER_CALLER.fullmatch(params.get("From") or "")
    call_sid = params.get("CallSid") or ""
    if caller is None or not CALL_SID.fullmatch(call_sid):
        return False
    return bus.register(call_sid, caller[1])


@router.post("/connect-action")
async def connect_action(request: Request, params: SignedParams) -> Response:
    """Twilio calls this when the ConversationRelay session is over."""
    lines: FixedLines = request.app.state.lines
    status = params.get("SessionStatus")
    end_reason = _end_reason(params.get("HandoffData"))
    log_event(
        logger,
        "connect_action",
        call_sid=params.get("CallSid"),
        session_status=status,
        end_reason=end_reason,
        error_code=params.get("ErrorCode"),
    )
    calls: LiveCalls = request.app.state.live_calls
    calls.close(params.get("CallSid") or "", "error" if status == "failed" else "caller_left")
    if status == "failed":
        return _xml(say_and_hangup_twiml(lines.system_trouble))
    if status == "ended":
        # Only this server ends a session. The closing line is spoken here, not over the
        # socket, so the hang-up cannot cut it off. Meena says her own goodbye before that.
        line = closing_line(lines, end_reason or "time_limit")
        return _xml(say_and_hangup_twiml(line) if line else hangup_twiml())
    return _xml(hangup_twiml())


def _end_reason(handoff_data: str | None) -> EndReason | None:
    """Our own reason code from HandoffData, for logs; anything else is dropped."""
    try:
        reason = json.loads(handoff_data or "{}").get("reason")
    except (ValueError, AttributeError):
        return None
    return next((known for known in get_args(EndReason) if known == reason), None)
