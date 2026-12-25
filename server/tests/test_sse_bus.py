import asyncio
import json
from typing import Any

from app.contracts_models import SSE_EVENT, SseEvent
from app.infra.sse_bus import EventBus, Subscription
from tests.conftest import CALL_SID, IDENTITY

OTHER_SID = "CA" + "5" * 32


def state(n: int, call_sid: str = CALL_SID) -> SseEvent:
    states = ["disclosure", "listening", "thinking", "speaking"]
    return SSE_EVENT.validate_json(
        json.dumps(
            {
                "v": 1,
                "call_id": call_sid,
                "ts": f"2026-12-24T00:00:{n:02d}Z",
                "type": "state.changed",
                "data": {"state": states[n % 4]},
            }
        )
    )


def ids(items: list[tuple[int, str]]) -> list[int]:
    return [event_id for event_id, _ in items]


def drain(sub: Subscription) -> list[tuple[int, str]]:
    items = []
    while not sub.queue.empty():
        items.append(sub.queue.get_nowait())
    return items


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_events_before_subscribe_are_replayed_in_order_then_live() -> None:
    bus = EventBus()
    bus.register(CALL_SID, IDENTITY)
    for n in range(3):
        assert bus.publish(state(n))
    sub = bus.subscribe(CALL_SID)
    assert sub is not None
    assert ids(sub.backlog) == [1, 2, 3]
    assert SSE_EVENT.validate_json(sub.backlog[0][1]) == state(0)
    bus.publish(state(3))
    assert ids(drain(sub)) == [4]  # live, no duplicate of the backlog


def test_resume_after_last_event_id() -> None:
    bus = EventBus()
    bus.register(CALL_SID, IDENTITY)
    for n in range(4):
        bus.publish(state(n))
    sub = bus.subscribe(CALL_SID, after_id=2)
    assert sub is not None and ids(sub.backlog) == [3, 4]


def test_events_go_only_to_their_own_call() -> None:
    bus = EventBus()
    bus.register(CALL_SID, IDENTITY)
    bus.register(OTHER_SID, IDENTITY)
    sub = bus.subscribe(OTHER_SID)
    bus.publish(state(0))
    assert sub is not None and drain(sub) == []


def test_unregistered_calls_get_nothing() -> None:
    bus = EventBus()
    assert not bus.publish(state(0))
    assert bus.subscribe(CALL_SID) is None
    assert bus.owner(CALL_SID) is None


def test_first_owner_wins() -> None:
    bus = EventBus()
    assert bus.register(CALL_SID, IDENTITY)
    assert bus.register(CALL_SID, IDENTITY)  # a retried webhook
    assert not bus.register(CALL_SID, "trainee_" + "9" * 16)
    assert bus.owner(CALL_SID) == IDENTITY


def test_buffer_keeps_the_newest_events() -> None:
    bus = EventBus(buffer_events=2)
    bus.register(CALL_SID, IDENTITY)
    for n in range(4):
        bus.publish(state(n))
    sub = bus.subscribe(CALL_SID)
    assert sub is not None and ids(sub.backlog) == [3, 4]


def test_slow_subscriber_is_dropped_and_keeps_what_it_has() -> None:
    bus = EventBus(queue_events=2)
    bus.register(CALL_SID, IDENTITY)
    sub = bus.subscribe(CALL_SID)
    for n in range(3):
        bus.publish(state(n))
    assert sub is not None and sub.dropped
    assert ids(drain(sub)) == [1, 2]
    bus.publish(state(3))
    assert drain(sub) == []


def test_oldest_call_is_dropped_at_the_cap() -> None:
    bus = EventBus(max_calls=1)
    bus.register(CALL_SID, IDENTITY)
    sub = bus.subscribe(CALL_SID)
    bus.register(OTHER_SID, IDENTITY)
    assert bus.owner(CALL_SID) is None and bus.owner(OTHER_SID) == IDENTITY
    assert sub is not None and sub.dropped


def test_calls_expire() -> None:
    clock = Clock()
    bus = EventBus(clock=clock, ttl_seconds=10)
    bus.register(CALL_SID, IDENTITY)
    clock.now = 11
    assert bus.owner(CALL_SID) is None
    assert not bus.publish(state(0))
    bus.register(OTHER_SID, IDENTITY)  # prunes the expired call
    assert bus.register(CALL_SID, "trainee_" + "9" * 16)


def test_unsubscribed_streams_get_no_more_events() -> None:
    bus = EventBus()
    bus.register(CALL_SID, IDENTITY)
    sub = bus.subscribe(CALL_SID)
    assert sub is not None
    bus.unsubscribe(CALL_SID, sub)
    bus.publish(state(0))
    assert drain(sub) == []


def test_live_events_reach_a_waiting_subscriber() -> None:
    async def scenario() -> list[Any]:
        bus = EventBus()
        bus.register(CALL_SID, IDENTITY)
        sub = bus.subscribe(CALL_SID)
        assert sub is not None
        waiter = asyncio.create_task(sub.queue.get())
        await asyncio.sleep(0)
        bus.publish(state(0))
        return [await waiter]

    assert ids(asyncio.run(scenario())) == [1]
