"""FastAPI application factory. Run with: uvicorn app.main:create_app --factory"""

import asyncio
import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import sse, text_twin, voice_token
from app.api.sse import ConnectionSlots
from app.api.text_twin import TextSessions
from app.content import load_fixed_lines
from app.contracts_models import SseEvent
from app.core.facts import load_facts
from app.core.persona import Persona
from app.core.rubric import load_rubric
from app.core.scenario import Scenario, load_scenarios
from app.core.session import CallSession
from app.core.tagger import Tagger
from app.infra.budget import NoBudget
from app.infra.db import migrate
from app.infra.errors import error_response
from app.infra.limits import SlidingWindowLimiter
from app.infra.logging import configure_logging, log_event
from app.infra.settings import Settings
from app.infra.sse_bus import EventBus
from app.infra.twilio_signature import InvalidSignatureError
from app.llm.base import LLMClient, LLMError, LLMRejectedError, failure_fields
from app.llm.factory import create_llm_client
from app.relay import routes, ws_relay
from app.relay.live_calls import LiveCalls
from app.relay.twiml import LANGUAGE

logger = logging.getLogger(__name__)


async def _invalid_signature(_request: Request, _exc: Exception) -> JSONResponse:
    return error_response("INVALID_SIGNATURE", "This request could not be verified.", 403)


async def healthz() -> dict[str, str]:
    return {"status": "ok"}


def _session_factory(
    app: FastAPI,
) -> Callable[[str, Scenario, Callable[[SseEvent], object]], CallSession]:
    """Everything calls share is loaded here, once, so a broken file stops the boot."""
    state = app.state
    rubric = load_rubric()
    tagger = Tagger(state.llm, load_facts())
    persona = Persona(state.llm, state.lines, timeout_s=state.settings.llm_timeout_ms / 1000)

    def new_session(
        call_id: str, scenario: Scenario, emit: Callable[[SseEvent], object]
    ) -> CallSession:
        return CallSession(
            call_id,
            scenario,
            LANGUAGE,
            tagger=tagger,
            persona=persona,
            rubric=rubric,
            lines=state.lines,
            emit=emit,
        )

    return new_session


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Before serving: a failed migration stops startup.
    await asyncio.to_thread(migrate, app.state.settings.database_path)
    try:
        await app.state.llm.verify()
    except LLMRejectedError as rejected:
        log_event(logger, "startup.llm_rejected", level=logging.CRITICAL, detail=str(rejected))
        raise
    except LLMError as error:  # an outage must not stop a restart: calls have fallbacks
        why = failure_fields(error.reason, error.usage, error.cause)
        log_event(logger, "startup.llm_unverified", level=logging.WARNING, **why)
    yield
    await app.state.llm.aclose()


def create_app(settings: Settings | None = None, llm: LLMClient | None = None) -> FastAPI:
    """llm: tests pass a scripted client; otherwise the configured provider is used."""
    configure_logging()
    app = FastAPI(title="Meena", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.state.settings = settings or Settings.from_env()
    app.state.lines = load_fixed_lines()
    app.state.event_bus = EventBus()
    app.state.budget = NoBudget()
    app.state.scenarios = load_scenarios()
    app.state.llm = llm or create_llm_client(app.state.settings)
    new_session = _session_factory(app)
    publish = app.state.event_bus.publish  # phone calls are not registered: nothing is shown
    app.state.live_calls = LiveCalls(lambda sid, scenario: new_session(sid, scenario, publish))
    app.state.text_sessions = TextSessions(new_session)
    app.state.text_limiter = SlidingWindowLimiter(
        limit=app.state.settings.rate_limit_text_sessions_per_ip_hour, window_seconds=3600
    )
    app.state.sse_slots = ConnectionSlots(app.state.settings.sse_max_connections)
    app.state.token_limiter = SlidingWindowLimiter(
        limit=app.state.settings.rate_limit_browser_calls_per_ip_hour, window_seconds=3600
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=app.state.settings.web_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-Browser-Id"],
        allow_credentials=False,
    )
    app.add_exception_handler(InvalidSignatureError, _invalid_signature)
    app.add_api_route("/healthz", healthz, methods=["GET"])
    app.include_router(routes.router)
    app.include_router(ws_relay.router)
    app.include_router(sse.router)
    app.include_router(voice_token.router)
    app.include_router(text_twin.router)
    return app
