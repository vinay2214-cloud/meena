"""One whole call with a scripted LLM: tagger and persona replies alternate in the scripts."""

import asyncio
import json
import logging
from typing import Any

import pytest

from app.content import load_fixed_lines
from app.contracts_models import SseEvent
from app.core import session as session_module
from app.core.facts import load_facts
from app.core.persona import Persona
from app.core.rubric import load_rubric
from app.core.scenario import load_scenarios
from app.core.session import CallSession
from app.core.tagger import Tagger
from app.llm.base import LLMError, Message
from tests.fakes import HANG, FakeLLM

LINES = load_fixed_lines()
S1 = load_scenarios()["S1"]
OPENING = Message("assistant", S1.opening_line)
DOWN = [LLMError("unavailable")]


def tags(*codes: str, quote: str = "", **safety: bool) -> list[str]:
    events = [{"code": code, "evidence": quote} for code in codes]
    return [json.dumps({"events": events, "safety": safety})]


def make(*scripts: Any, timeout_s: float = 1) -> tuple[CallSession, list[SseEvent], FakeLLM]:
    llm, events = FakeLLM(*scripts), list[SseEvent]()
    session = CallSession(
        "CA0",
        S1,
        "en-IN",
        tagger=Tagger(llm, load_facts(), deadline_s=timeout_s),
        persona=Persona(llm, LINES, timeout_s=timeout_s),
        rubric=load_rubric(),
        lines=LINES,
        emit=events.append,
    )
    session.start()
    events.clear()
    return session, events, llm


async def say(session: CallSession, text: str) -> list[str]:
    return [speech.text async for speech in session.turn(text)]


def kinds(events: list[SseEvent]) -> list[str]:
    return [e.data.state if e.type == "state.changed" else e.type for e in events]


def test_a_turn_is_scored_answered_and_shown() -> None:
    session, events, llm = make(
        tags("ASK_PERMISSION", quote="May I ask"), ["He had fever. ", "I did not sleep."]
    )
    assert asyncio.run(say(session, "May I ask why?")) == ["He had fever.", "I did not sleep."]
    assert kinds(events) == [
        "turn.user", "thinking", "turn.tags", "trust.changed", "speaking",
        "turn.meena.delta", "turn.meena.delta", "turn.meena.completed",
    ]  # fmt: skip
    data = [event.data.model_dump() for event in events]
    assert data[0] == {"idx": 1, "text": "May I ask why?", "lang": "en-IN"}
    assert data[2]["events"] == [{"code": "ASK_PERMISSION", "evidence": "May I ask", "delta": 5}]
    assert data[3] == {
        "trust": 35, "stance": "listening", "delta": 5, "reason_codes": ["ASK_PERMISSION"],
    }  # fmt: skip
    assert data[-1]["idx"] == 2 and data[-1]["text"] == "He had fever. I did not sleep."
    assert session.history == [
        OPENING,
        Message("user", "May I ask why?"),
        Message("assistant", "He had fever. I did not sleep."),
    ]
    assert session.ended is None and "ask_back" not in llm.requests[1].system


def test_start_shows_the_opening_line_and_starting_trust() -> None:
    session, events, _ = make()
    session.start()
    session.listening()
    assert kinds(events) == [
        "call.started", "disclosure", "trust.changed", "turn.meena.completed", "listening",
    ]  # fmt: skip


@pytest.mark.parametrize("words", ["Pause", "I'm not ready. Please pause."])
def test_pause_works_without_a_model(words: str) -> None:
    session, events, llm = make()
    assert asyncio.run(say(session, words)) == [] and llm.requests == []
    assert session.ended == "pause" and session.finish("pause") == "PAUSED"
    assert kinds(events) == [
        "turn.user", "safety.flag", "turn.meena.completed", "paused", "call.completed",
    ]  # fmt: skip


def test_a_pause_only_the_tagger_hears_ends_without_scoring() -> None:
    session, _, _ = make(tags("PRESSURE", quote="enough", pause_request=True))
    assert asyncio.run(say(session, "That is enough for me today")) == []
    assert session.ended == "pause" and session.state.trust == S1.trust_start


def test_waiting_is_covered_by_fillers(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(session_module, "FILLER_AFTER_S", 0.02)
    monkeypatch.setattr(session_module, "FILLER_GAP_S", 0.02)
    session, events, _ = make([HANG], [HANG], timeout_s=0.2)  # tagger and persona both time out
    *fillers, last = asyncio.run(say(session, "Hello"))
    assert last == LINES.bad_line and fillers[:4] == [*LINES.filler, LINES.filler[0]]
    done = events[-1].data.model_dump()
    assert done["filler_used"] and done["text"] == LINES.bad_line and done["latency_ms"] >= 300
    assert session.state.trust == S1.trust_start and session.state.turn == 1


def test_three_failed_replies_in_a_row_end_the_call() -> None:
    fail = (tags(), DOWN, DOWN)  # the persona tries twice
    session, events, _ = make(*fail, *fail, tags(), ["Yes."], *fail, *fail, *fail)

    async def run() -> list[list[str]]:
        return [await say(session, "Hello") for _ in range(6)]

    bad = [LINES.bad_line]
    assert asyncio.run(run()) == [bad, bad, ["Yes."], bad, bad, []]
    assert session.ended == "error" and session.finish("error") == "TIMEOUT"
    assert events[-3].data.model_dump()["text"] == LINES.system_trouble


def test_an_unexpected_crash_still_speaks(monkeypatch: pytest.MonkeyPatch) -> None:
    session, events, _ = make(tags(), tags(), ["Yes."])
    with monkeypatch.context() as patch:
        patch.setattr(session_module, "apply_turn", None)
        assert asyncio.run(say(session, "Hello")) == [LINES.bad_line]
    assert asyncio.run(say(session, "Hello again")) == ["Yes."]
    users = [event.data.model_dump() for event in events if event.type == "turn.user"]
    assert [(user["idx"], user["text"]) for user in users] == [(1, "Hello"), (3, "Hello again")]


def test_a_broken_console_does_not_break_the_call() -> None:
    session, _, _ = make(tags(), ["Yes."])
    session._emit_event = lambda _event: 1 / 0
    assert asyncio.run(say(session, "Hello")) == ["Yes."]


def test_a_blocked_reply_is_flagged(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    session, events, _ = make(tags(), ["Give him 5 ml."])
    assert asyncio.run(say(session, "What should I tell you")) == [LINES.bad_line]
    assert "safety.flag" in kinds(events)
    assert "5 ml" not in str(events) + str([vars(r) for r in caplog.records])


def test_meena_ends_the_call_after_her_goodbye() -> None:
    session, _, _ = make(tags(abuse=True), ["I am keeping the phone now."])
    assert asyncio.run(say(session, "You fool")) == ["I am keeping the phone now."]
    assert session.ended == "meena_ended" and session.finish("meena_ended") == "ENDED_BY_MEENA"
    assert session.finish("caller_left") == "ENDED_BY_MEENA"


async def cancel_after(session: CallSession, text: str, seconds: float) -> None:
    task = asyncio.create_task(say(session, text))
    await asyncio.sleep(seconds)
    task.cancel()
    await asyncio.wait({task})
    assert task.cancelled()


def test_words_cut_off_before_scoring_join_the_next_turn() -> None:
    session, events, llm = make([HANG], tags("OPEN_Q", quote="may I ask why"), ["Yes."])

    async def run() -> None:
        await cancel_after(session, "Hello Meena may I", 0.05)
        assert await say(session, "ask why") == ["Yes."]

    asyncio.run(run())
    assert llm.cancelled == 1 and session.state.turn == 1 and session.state.trust == 34
    assert [e.data.model_dump()["idx"] for e in events if e.type == "turn.user"] == [1, 1]
    assert session.history[1:] == [
        Message("user", "Hello Meena may I ask why"),
        Message("assistant", "Yes."),
    ]


def test_an_interruption_keeps_only_what_was_heard() -> None:
    session, events, llm = make(tags(), ["He had fever last time. ", HANG], tags(), ["Yes."])

    async def run() -> None:
        await cancel_after(session, "Hello", 0.05)
        session.interrupted("He had fe", 700)
        session.interrupted("", 0)  # repeated: nothing left to cut
        await say(session, "Sorry, go on")

    asyncio.run(run())
    assert llm.cancelled == 1
    assert session.history[2] == Message("assistant", "He had fe") and len(session.history) == 5
    cut = [event.data.model_dump() for event in events if event.type == "turn.interrupted"]
    assert cut == [{"idx": 2, "truncated_text": "He had fe", "duration_until_interrupt_ms": 700}]


def test_interrupting_a_filler_leaves_earlier_lines_alone() -> None:
    session, events, _ = make([HANG])

    async def run() -> None:
        await cancel_after(session, "Hello", 0.02)
        session.interrupted("Hmm", 200)

    asyncio.run(run())
    assert session.history == [OPENING] and "turn.interrupted" not in kinds(events)
