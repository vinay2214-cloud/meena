"""The text version of a practice call, without Twilio. So far it creates the session.

The kill switch does not close this: its message sends people here.
"""

import asyncio
import logging
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from app.content import FixedLines
from app.contracts_models import (
    TextSessionRequest,
    TextSessionResponse,
)
from app.core.scenario import Scenario
from app.infra.browser_id import valid_or_new
from app.infra.budget import Budget
from app.infra.errors import error_response
from app.infra.limits import SlidingWindowLimiter
from app.infra.logging import log_event
from app.infra.settings import Settings

OPEN_WITHIN_SECONDS = 300.0
MAX_WAITING = 200  # sessions created but not opened yet
MAX_BODY_BYTES = 1_000


logger = logging.getLogger(__name__)
router = APIRouter()


class TextSessions:
    """Sessions waiting for their socket. In memory, one instance."""

    def __init__(self) -> None:
        self._waiting: dict[str, tuple[Scenario, float]] = {}

    def create(self, scenario: Scenario, now: float) -> str | None:
        """None when too many are waiting."""
        self._waiting = {k: v for k, v in self._waiting.items() if v[1] > now}
        if len(self._waiting) >= MAX_WAITING:
            return None
        session_id = f"txt_{secrets.token_hex(16)}"
        self._waiting[session_id] = (scenario, now + OPEN_WITHIN_SECONDS)
        return session_id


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
