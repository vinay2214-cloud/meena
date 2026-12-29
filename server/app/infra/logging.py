"""JSON-line logs. Never pass transcripts, phone numbers or raw payloads to these helpers."""

import json
import logging
import re
from datetime import UTC, datetime

# The SSE stream key travels in the query string (EventSource cannot send headers).
_KEY_PARAM = re.compile(r"([?&]key=)[^&\s\"\\]*")


def redact(text: str) -> str:
    return _KEY_PARAM.sub(r"\1[redacted]", text)


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        line: dict[str, object] = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "event": record.getMessage(),
            **getattr(record, "fields", {}),
        }
        if record.exc_info and record.exc_info[0]:
            # Type only: exception text can quote the caller's words.
            line["error"] = record.exc_info[0].__name__
        # Applied to the whole line, so access-log paths and any field are covered.
        return redact(json.dumps(line))


def configure_logging() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(logging.INFO)
    for name in ("uvicorn", "uvicorn.error"):
        logger = logging.getLogger(name)
        logger.handlers = []
        logger.propagate = True
    # One INFO line per model request; our own events cover that.
    for name in ("google_genai", "httpx2"):
        logging.getLogger(name).setLevel(logging.WARNING)
    # Access lines carry client IP addresses.
    logging.getLogger("uvicorn.access").disabled = True


def log_event(
    logger: logging.Logger, event: str, *, level: int = logging.INFO, **fields: object
) -> None:
    logger.log(level, event, extra={"fields": fields})
