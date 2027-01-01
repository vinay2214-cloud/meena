"""The signed random ID that lets Meena remember a browser (docs/05 section 1). Never log it.

browser_id = <random hex>.<HMAC_SHA256(MEMORY_KEY, "browser:" + random)>
"""

import hashlib
import hmac
import re
import secrets

from pydantic import SecretStr

_SHAPE = re.compile(r"([0-9a-f]{32})\.([0-9a-f]{64})")


def _sign(memory_key: SecretStr, random: str) -> str:
    message = f"browser:{random}".encode()
    digest = hmac.new(memory_key.get_secret_value().encode(), message, hashlib.sha256).hexdigest()
    return f"{random}.{digest}"


def valid_or_new(memory_key: SecretStr, sent: str | None) -> str:
    """The ID sent, if we signed it. Otherwise a new one: never refused."""
    match = _SHAPE.fullmatch(sent or "")
    if match and hmac.compare_digest(_sign(memory_key, match[1]), match[0]):
        return match[0]
    return _sign(memory_key, secrets.token_hex(16))
