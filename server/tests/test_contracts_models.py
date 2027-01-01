"""The contract file, the pydantic models and turn-tags.schema.json must agree."""

import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from app.contracts_models import SSE_EVENT, USER_FRAME, TextSessionResponse, TurnTags

CONTRACTS = Path(__file__).parents[2] / "contracts"
SCHEMA = json.loads((CONTRACTS / "sse-event.schema.json").read_text())
TAGS = json.loads((CONTRACTS / "turn-tags.schema.json").read_text())["properties"]
FIXTURE = (CONTRACTS / "examples" / "sse-stream.ndjson").read_text().splitlines()
CODE_ONLY = [
    "FACT_CONTRADICTION",
    "MEMORY_LAST_CALL_AGREED_OR_DEFERRED",
    "MEMORY_FELT_PRESSURED",
    "MEMORY_BROKEN_PROMISE",
]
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
    if "const" in node:
        return {"const": node["const"]}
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
        assert all(
            fields[name] == source[name] for name in fields.keys() & source.keys() - {"code"}
        )
    assert data["promises"] == TAGS["promises"]


def test_turn_tags_model_matches_contract() -> None:
    def undefaulted(node: Any) -> Any:
        if isinstance(node, dict):
            return {k: undefaulted(v) for k, v in node.items() if k != "default"}
        return node

    schema = TurnTags.model_json_schema()
    model = _plain(schema, schema["$defs"])
    assert model["properties"] == undefaulted(TAGS)
    assert model["required"] == ["events"] and model["additionalProperties"] is False
    example = (CONTRACTS / "examples" / "turn-tags.example.json").read_text()
    assert len(TurnTags.model_validate_json(example).events) == 2


def test_reason_codes_are_the_tagger_codes_plus_code_only_ones() -> None:
    tagger = TAGS["events"]["items"]["properties"]["code"]["enum"]
    applied = BRANCHES["turn.tags"]["properties"]["events"]["items"]["properties"]["code"]
    reasons = BRANCHES["trust.changed"]["properties"]["reason_codes"]["items"]
    assert applied == reasons
    assert reasons["enum"] == [*tagger, *CODE_ONLY]
    assert len(reasons["enum"]) == len(set(reasons["enum"])) == 22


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
        ("usage.update", {"spent_usd": 1, "daily_cap_usd": 10}),
        ("usage.update", {"spent_usd": 1, "cap_usd": 10, "period": "day", "status": "ok"}),
        ("usage.update", {"spent_usd": 1, "cap_usd": 10, "period": "month"}),
        ("usage.update", {"spent_usd": 9, "cap_usd": 10, "period": "month", "status": "high"}),
        ("trust.changed", {"trust": 30, "stance": "guarded", "delta": 0, "reason_codes": ["X"]}),
    ],
)
def test_events_outside_the_contract_are_rejected(event_type: str, data: dict[str, Any]) -> None:
    event = {"v": 1, "call_id": "c", "ts": "2026-12-22T00:00:00Z", "type": event_type, "data": data}
    with pytest.raises(ValidationError):
        SSE_EVENT.validate_json(json.dumps(event))


@pytest.mark.parametrize(
    ("event_type", "data"),
    [
        (
            "usage.update",
            {"spent_usd": 8.25, "cap_usd": 10, "period": "month", "status": "warning"},
        ),
        (
            "trust.changed",
            {
                "trust": 22.5,
                "stance": "guarded",
                "delta": -8,
                "reason_codes": ["FACT_CONTRADICTION"],
            },
        ),
        (
            "trust.changed",
            {
                "trust": 36,
                "stance": "listening",
                "delta": 6,
                "reason_codes": ["MEMORY_LAST_CALL_AGREED_OR_DEFERRED"],
            },
        ),
    ],
)
def test_new_shapes_are_accepted(event_type: str, data: dict[str, Any]) -> None:
    event = {"v": 1, "call_id": "c", "ts": "2026-12-22T00:00:00Z", "type": event_type, "data": data}
    assert SSE_EVENT.validate_json(json.dumps(event)).type == event_type


def test_text_models_match_their_contracts() -> None:
    session = json.loads((CONTRACTS / "text-session.schema.json").read_text())
    model = TextSessionResponse.model_json_schema()
    assert model["required"] == session["required"]
    for name, field in session["properties"].items():
        ours = {k: v for k, v in model["properties"][name].items() if k != "title"}
        assert ours == {k: v for k, v in field.items() if k != "description"}

    chat = json.loads((CONTRACTS / "text-chat.schema.json").read_text())
    frames = {b["properties"]["type"]["const"]: b["properties"]["data"] for b in chat["oneOf"]}
    del frames["error"]  # sent, not received; tests/test_text_twin.py checks it
    schema = USER_FRAME.json_schema()
    for kind, ref in schema["discriminator"]["mapping"].items():
        data = _plain({"$ref": ref}, schema["$defs"])["properties"]["data"]
        assert {"properties": {}, **frames.pop(kind)} == {"properties": {}, **data}
    assert frames == {}
