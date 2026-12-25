from typing import Any

import pytest
from pydantic import ValidationError

from app.memory.base import MemorySnapshot, MemoryStore

PROMISE = {
    "text": "I will come on Tuesday",
    "made_at": "2026-12-25T10:00:00Z",
    "due_hint": "Tuesday",
}


def test_new_caller_has_an_empty_snapshot() -> None:
    snapshot = MemorySnapshot()
    assert snapshot.calls_count == 0 and snapshot.promises == () and snapshot.traits == ()


def test_snapshot_round_trips_through_json() -> None:
    snapshot = MemorySnapshot.model_validate(
        {
            "calls_count": 1,
            "last_outcome": "DEFERRED",
            "last_stance": "listening",
            "traits": ["felt_pressured"],
            "promises": [PROMISE],
            "last_concern": "fever",
        }
    )
    assert snapshot.promises[0].status == "open"
    assert MemorySnapshot.model_validate_json(snapshot.model_dump_json()) == snapshot


@pytest.mark.parametrize(
    "bad",
    [
        {"promises": [PROMISE | {"status": "maybe"}]},
        {"promises": [PROMISE | {"made_at": "2026-12-25T10:00:00"}]},  # no timezone
        {"promises": [PROMISE | {"text": "x" * 121}]},
        {"last_outcome": "CONVINCED"},
        {"last_stance": "hostile"},
        {"traits": ["Felt Pressured"]},
        {"calls_count": -1},
        {"phone": "+15555550100"},  # unknown fields are refused
    ],
)
def test_snapshot_rejects_values_outside_the_design(bad: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        MemorySnapshot.model_validate(bad)


class _InMemory:
    def __init__(self) -> None:
        self.data: dict[str, MemorySnapshot] = {}

    async def load(self, caller_key: str, scenario_id: str) -> MemorySnapshot:
        return self.data.get(caller_key, MemorySnapshot())

    async def save(self, caller_key: str, snapshot: MemorySnapshot) -> None:
        self.data[caller_key] = snapshot

    async def forget(self, caller_key: str) -> None:
        self.data.pop(caller_key, None)


def test_an_adapter_satisfies_the_protocol() -> None:
    store: MemoryStore = _InMemory()  # mypy checks the shape
    assert store is not None
