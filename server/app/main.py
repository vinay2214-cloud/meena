"""FastAPI application factory. Run with: uvicorn app.main:create_app --factory"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api import sse
from app.content import load_fixed_lines
from app.infra.logging import configure_logging
from app.infra.settings import Settings
from app.infra.twilio_signature import InvalidSignatureError
from app.relay import routes, ws_relay


async def _invalid_signature(_request: Request, _exc: Exception) -> JSONResponse:
    error = {"code": "INVALID_SIGNATURE", "message": "This request could not be verified."}
    return JSONResponse({"error": error}, status_code=403)


async def healthz() -> dict[str, str]:
    return {"status": "ok"}


def create_app(settings: Settings | None = None) -> FastAPI:
    configure_logging()
    app = FastAPI(title="Meena", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.settings = settings or Settings.from_env()
    app.state.lines = load_fixed_lines()
    app.add_exception_handler(InvalidSignatureError, _invalid_signature)
    app.add_api_route("/healthz", healthz, methods=["GET"])
    app.include_router(routes.router)
    app.include_router(ws_relay.router)
    app.include_router(sse.router)
    return app
