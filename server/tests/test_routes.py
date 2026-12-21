"""Golden rule 3: nothing in this server can place a call."""

from pathlib import Path

from fastapi.routing import iter_route_contexts

from app.infra.settings import Settings
from app.main import create_app

APP_DIR = Path(__file__).resolve().parents[1] / "app"

ALLOWED = {"/healthz", "/twiml", "/connect-action", "/ws/relay", "/sse/calls/{call_id}"}


def test_route_allowlist(settings: Settings) -> None:
    """A new route must be added here on purpose, and reviewed."""
    routes = iter_route_contexts(create_app(settings).routes)
    # A mount or unknown route type has no path here, so it fails the comparison too.
    assert {getattr(route, "path", None) for route in routes} == ALLOWED


def test_no_outbound_call_code() -> None:
    sources = [p for p in APP_DIR.rglob("*.py") if not p.name.startswith("._")]
    assert sources
    for source in sources:
        text = source.read_text(encoding="utf-8")
        for banned in ("twilio.rest", "calls.create", ".dial("):
            assert banned not in text, f"{banned} in {source.name}"
