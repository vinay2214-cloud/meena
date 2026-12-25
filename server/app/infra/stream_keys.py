"""Keys that let a browser open the event streams of the calls its token started.

stream_key = HMAC_SHA256(MEMORY_KEY, "sse:" + identity), as hex (docs/02 section 12).
Never log a key.
"""

import hashlib
import hmac

from pydantic import SecretStr


def stream_key(memory_key: SecretStr, identity: str) -> str:
    message = f"sse:{identity}".encode()
    return hmac.new(memory_key.get_secret_value().encode(), message, hashlib.sha256).hexdigest()


def key_matches(memory_key: SecretStr, identity: str, key: str) -> bool:
    # Bytes, so a non-ASCII key compares as unequal instead of raising.
    return hmac.compare_digest(stream_key(memory_key, identity).encode(), key.encode())
