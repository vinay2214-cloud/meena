"""The contract file, the pydantic models and turn-tags.schema.json must agree."""

import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from app.contracts_models import SSE_EVENT

CONTRACTS = Path(__file__).parents[2] / "contracts"
SCHEMA = json.loads((CONTRACTS / "sse-event.schema.json").read_text())
TAGS = json.loads((CONTRACTS / "turn-tags.schema.json").read_text())["properties"]
FIXTURE = (CONTRACTS / "examples" / "sse-stream.ndjson").read_text().splitlines()
BRANCHES = {b["properties"]["type"]["const"]: b["properties"]["data"] for b in SCHEMA["oneOf"]}


def _plain(node: Any, defs: dict[str, Any]) -> Any:
    """Rewrite pydantic's JSON Schema in the contract's style: refs inlined, no titles."""
    if isinstance(node, list):
        return [_plain(item, defs) for item in node]
    if not isinstance(node, dict):
        return node
    if "$ref" in node:
        return _plain(defs[node["$ref"].rsplit("/", 1)[1]], defs)
    if "anyOf" in node:  # `X | None`
        value, null = node["anyOf"]
        assert null == {"type": "null"}
        return {**_plain(value, defs), "type": [value["type"], "null"]}
    if "enum" in node:
        return {"enum": node["enum"]}
    out = {k: _plain(v, defs) for k, v in node.items() if k not in {"title", "default"}}
    if "properties" in node:  # a field may itself be called "title"
        out["properties"] = {k: _plain(v, defs) for k, v in node["properties"].items()}
    return out


def _model_schemas() -> dict[str, Any]:
    schema = SSE_EVENT.json_schema()
    defs = schema["$defs"]
    refs = schema["discriminator"]["mapping"]
    return {event_type: _plain({"$ref": ref}, defs) for event_type, ref in refs.items()}


def test_every_type_has_exactly_one_branch() -> None:
    assert len(SCHEMA["oneOf"]) == len(BRANCHES)
    assert list(BRANCHES) == SCHEMA["properties"]["type"]["enum"]
    assert set(_model_schemas()) == set(BRANCHES)


@pytest.mark.parametrize("event_type", BRANCHES)
def test_model_matches_contract(event_type: str) -> None:
    model = _model_schemas()[event_type]
    assert model["properties"]["data"] == BRANCHES[event_type]
    assert model["required"] == [*SCHEMA["required"][:3], "type", "data"]
    assert model["additionalProperties"] is SCHEMA["additionalProperties"] is False
    for field in ("call_id", "ts"):
        assert model["properties"][field] == SCHEMA["properties"][field]


def test_shared_shapes_mirror_turn_tags() -> None:
    data = BRANCHES["turn.tags"]["properties"]
    for ours, theirs in (("events", "events"), ("fact_checks", "fact_claims")):
        assert data[ours]["maxItems"] == TAGS[theirs]["maxItems"]
        fields, source = (s["items"]["properties"] for s in (data[ours], TAGS[theirs]))
        assert all(fields[name] == source[name] for name in fields.keys() & source.keys())
    assert data["promises"] == TAGS["promises"]
    codes = TAGS["events"]["items"]["properties"]["code"]
    assert BRANCHES["trust.changed"]["properties"]["reason_codes"]["items"] == codes


@pytest.mark.parametrize("line", FIXTURE)
def test_example_stream_round_trips(line: str) -> None:
    assert json.loads(SSE_EVENT.dump_json(SSE_EVENT.validate_json(line))) == json.loads(line)


@pytest.mark.parametrize(
    ("event_type", "data"),
    [
        ("call.unknown", {}),
        ("state.changed", {"state": "listening", "extra": 1}),
        ("state.changed", {"state": "dancing"}),
        ("turn.meena.delta", {"idx": "2", "text_delta": "Hmm."}),
        ("turn.meena.delta", {"text_delta": "Hmm."}),
        ("feedback.ready", {"report_url": "https://evil.example.test/x"}),
        ("feedback.ready", {"report_url": "//evil.example.test/x"}),
        ("feedback.ready", {"report_url": "/report/x\n"}),
    ],
)
def test_events_outside_the_contract_are_rejected(event_type: str, data: dict[str, Any]) -> None:
    event = {"v": 1, "call_id": "c", "ts": "2026-12-22T00:00:00Z", "type": event_type, "data": data}
    with pytest.raises(ValidationError):
        SSE_EVENT.validate_json(json.dumps(event))
