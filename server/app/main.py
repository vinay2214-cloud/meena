"""FastAPI application factory. Run with: uvicorn app.main:create_app --factory"""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import sse, voice_token
from app.api.sse import ConnectionSlots
from app.content import load_fixed_lines
from app.infra.budget import NoBudget
from app.infra.db import migrate
from app.infra.errors import error_response
from app.infra.limits import SlidingWindowLimiter
from app.infra.logging import configure_logging
from app.infra.settings import Settings
from app.infra.sse_bus import EventBus
from app.infra.twilio_signature import InvalidSignatureError
from app.relay import routes, ws_relay


async def _invalid_signature(_request: Request, _exc: Exception) -> JSONResponse:
    return error_response("INVALID_SIGNATURE", "This request could not be verified.", 403)


async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Before serving: a failed migration stops startup.
    await asyncio.to_thread(migrate, app.state.settings.database_path)
    yield


def create_app(settings: Settings | None = None) -> FastAPI:
    configure_logging()
    app = FastAPI(title="Meena", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.state.settings = settings or Settings.from_env()
    app.state.lines = load_fixed_lines()
    app.state.event_bus = EventBus()
    app.state.budget = NoBudget()
    app.state.sse_slots = ConnectionSlots(app.state.settings.sse_max_connections)
    app.state.token_limiter = SlidingWindowLimiter(
        limit=app.state.settings.rate_limit_browser_calls_per_ip_hour, window_seconds=3600
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=app.state.settings.web_origins,
        allow_methods=["GET"],
        allow_credentials=False,
    )
    app.add_exception_handler(InvalidSignatureError, _invalid_signature)
    app.add_api_route("/healthz", healthz, methods=["GET"])
    app.include_router(routes.router)
    app.include_router(ws_relay.router)
    app.include_router(sse.router)
    app.include_router(voice_token.router)
    return app
