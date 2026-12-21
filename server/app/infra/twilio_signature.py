"""X-Twilio-Signature checks for webhooks and the ConversationRelay handshake.

URLs are rebuilt from PUBLIC_HOST, the address Twilio was given, because a tunnel or
proxy can rewrite the Host header and scheme this process sees.
"""

from urllib.parse import parse_qsl

from fastapi import Request, WebSocket
from starlette.datastructures import ImmutableMultiDict
from twilio.request_validator import RequestValidator

from app.infra.settings import Settings

SIGNATURE_HEADER = "X-Twilio-Signature"

TwilioParams = ImmutableMultiDict[str, str]


class InvalidSignatureError(Exception):
    """The request did not prove that it came from Twilio."""


def _is_valid(settings: Settings, url: str, params: TwilioParams, signature: str) -> bool:
    validator = RequestValidator(settings.twilio_auth_token.get_secret_value())
    return bool(validator.validate(url, params, signature))


async def require_twilio_signature(request: Request) -> TwilioParams:
    """Dependency: reject unsigned webhooks and return the verified form parameters."""
    signature = request.headers.get(SIGNATURE_HEADER)
    if not signature:
        raise InvalidSignatureError
    settings: Settings = request.app.state.settings
    body = (await request.body()).decode("utf-8", errors="replace")
    params: TwilioParams = ImmutableMultiDict(parse_qsl(body, keep_blank_values=True))
    url = f"https://{settings.public_host}{request.url.path}"
    if request.url.query:
        url += f"?{request.url.query}"
    if not _is_valid(settings, url, params, signature):
        raise InvalidSignatureError
    return params


def is_signed_handshake(websocket: WebSocket) -> bool:
    """Check a WebSocket handshake against its full URL, query string included.

    Twilio may sign the path with or without a trailing slash, so both are tried.
    """
    signature = websocket.headers.get(SIGNATURE_HEADER)
    if not signature:
        return False
    settings: Settings = websocket.app.state.settings
    base = f"wss://{settings.public_host}{websocket.url.path.rstrip('/')}"
    query = f"?{websocket.url.query}" if websocket.url.query else ""
    empty: TwilioParams = ImmutableMultiDict()
    urls = (f"{base}{query}", f"{base}/{query}")
    return any(_is_valid(settings, url, empty, signature) for url in urls)
