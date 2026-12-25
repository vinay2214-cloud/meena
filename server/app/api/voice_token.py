"""Short-lived Voice SDK tokens for browser calls.

The token can only call the TwiML App, which answers with /twiml; it cannot receive
calls, and nothing here can make Twilio place a call to a number.
"""

import logging
import secrets
import time
from datetime import UTC, datetime

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse
from twilio.jwt.access_token import AccessToken
from twilio.jwt.access_token.grants import VoiceGrant

from app.content import FixedLines
from app.contracts_models import VoiceTokenResponse
from app.infra.budget import Budget
from app.infra.errors import error_response
from app.infra.limits import SlidingWindowLimiter
from app.infra.logging import log_event
from app.infra.settings import Settings
from app.infra.stream_keys import stream_key

TOKEN_TTL_SECONDS = 600

logger = logging.getLogger(__name__)
router = APIRouter()


def new_identity() -> str:
    """Random per token, so the token names no person."""
    return f"trainee_{secrets.token_hex(8)}"


def mint_voice_token(settings: Settings, identity: str, now: int) -> str:
    token = AccessToken(
        settings.twilio_account_sid,
        settings.twilio_api_key_sid,
        settings.twilio_api_key_secret.get_secret_value(),
        identity=identity,
        ttl=TOKEN_TTL_SECONDS,
        valid_until=now + TOKEN_TTL_SECONDS,
    )
    token.add_grant(
        VoiceGrant(outgoing_application_sid=settings.twilio_twiml_app_sid, incoming_allow=False)
    )
    return str(token.to_jwt())


@router.get("/api/voice/token")
async def voice_token(request: Request) -> Response:
    settings: Settings = request.app.state.settings
    lines: FixedLines = request.app.state.lines
    budget: Budget = request.app.state.budget
    # Order: kill switch, budget, per-IP limit. A refused request uses no IP allowance.
    if settings.kill_switch:
        return error_response("KILL_SWITCH", lines.demo_busy, 503)
    if budget.exhausted():
        log_event(logger, "voice_token.budget_exhausted", level=logging.WARNING)
        return error_response("BUDGET_EXHAUSTED", lines.demo_busy, 503)
    limiter: SlidingWindowLimiter = request.app.state.token_limiter
    # With a proxy in front, uvicorn sets request.client from X-Forwarded-For
    # only for addresses in FORWARDED_ALLOW_IPS.
    client_ip = request.client.host if request.client else "unknown"
    if not limiter.allow(client_ip):
        log_event(logger, "voice_token.rate_limited", level=logging.WARNING)
        return error_response("RATE_LIMITED", "Too many calls from here. Try again later.", 429)
    now = int(time.time())
    identity = new_identity()
    body = VoiceTokenResponse(
        token=mint_voice_token(settings, identity, now),
        identity=identity,
        expires_at=datetime.fromtimestamp(now + TOKEN_TTL_SECONDS, UTC),
        stream_key=stream_key(settings.memory_key, identity),
    )
    log_event(logger, "voice_token.minted", identity=identity)  # never the token or key
    return JSONResponse(body.model_dump(mode="json"), headers={"Cache-Control": "no-store"})
