import logging

import pytest

from app.infra.logging import JsonFormatter, redact

CALL_SID = "CA" + "3" * 32


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("GET /sse/calls/CA1?key=abc123 HTTP/1.1", "GET /sse/calls/CA1?key=[redacted] HTTP/1.1"),
        ("/sse/calls/CA1?x=1&key=abc123&y=2", "/sse/calls/CA1?x=1&key=[redacted]&y=2"),
        ('{"path": "/s?key=abc123"}', '{"path": "/s?key=[redacted]"}'),
        ("/s?monkey=1", "/s?monkey=1"),
    ],
)
def test_redact(raw: str, expected: str) -> None:
    assert redact(raw) == expected


def test_access_log_lines_never_carry_the_key() -> None:
    record = logging.LogRecord(
        "uvicorn.access", logging.INFO, __file__, 1, '%s - "%s %s HTTP/%s" %d',
        ("203.0.113.9:5000", "GET", f"/sse/calls/{CALL_SID}?key=" + "ab" * 32, "1.1", 200),
        None,
    )  # fmt: skip
    line = JsonFormatter().format(record)
    assert "ab" * 32 not in line and "key=[redacted]" in line
