"""Enums repeated across contracts/ must not drift, and the examples must use them."""

import json
from collections.abc import Iterator
from typing import Any

import pytest

from app.contracts_models import SSE_EVENT
from tests.test_contracts_models import BRANCHES, CONTRACTS

NEW = ["report", "memory", "text-session", "text-chat", "admin-status"]


def _schema(name: str) -> Any:
    return json.loads((CONTRACTS / f"{name}.schema.json").read_text())


def _enums(node: Any, field: str = "") -> Iterator[tuple[str, list[Any]]]:
    """(property name, enum without null) for every enum in a schema."""
    if isinstance(node, dict):
        if "enum" in node:
            yield field, [value for value in node["enum"] if value is not None]
        for key, value in node.items():
            yield from _enums(value, field if key == "items" else key)


@pytest.mark.parametrize("name", NEW)
def test_shared_enums_match_the_event_contract(name: str) -> None:
    outcome = BRANCHES["call.completed"]["properties"]["outcome"]["enum"]
    trust = BRANCHES["trust.changed"]["properties"]
    known = {
        "outcome": outcome,
        "last_outcome": outcome,
        "last_stance": trust["stance"]["enum"],
        "code": trust["reason_codes"]["items"]["enum"],
    }
    for field, values in _enums(_schema(name)):
        if name != "text-chat" and field in known:
            assert values == known[field], field


def test_admin_status_starts_with_the_usage_update_data() -> None:
    usage = BRANCHES["usage.update"]["properties"]
    assert dict(list(_schema("admin-status")["properties"].items())[:4]) == usage


def test_text_chat_example_is_events_and_chat_frames() -> None:
    chat = _schema("text-chat")["properties"]["type"]["enum"]
    lines = (CONTRACTS / "examples" / "text-chat.example.ndjson").read_text().splitlines()
    types = [json.loads(line)["type"] for line in lines]
    assert {"user.message", "user.end", "error"} <= set(types)
    for line, frame_type in zip(lines, types, strict=True):
        if frame_type not in chat:
            SSE_EVENT.validate_json(line)
