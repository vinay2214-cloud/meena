"""One call, from the first line to the outcome. The only owner of turn order, state and history.

Knows nothing about Twilio: the relay (S7c) and the text twin (S8) speak what turn() yields and
report interruptions. Every step is also emitted as a contracts/sse-event.schema.json event.
"""

import asyncio
import logging
import time
from collections.abc import AsyncGenerator, Callable, Iterator, Mapping
from contextlib import aclosing
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from itertools import cycle
from typing import Literal

from app.content import FixedLines
from app.contracts_models import SSE_EVENT, FactCheck, Outcome, SseEvent, TurnTags
from app.core.persona import Line, Persona
from app.core.rubric import Rubric
from app.core.safety import wants_pause
from app.core.scenario import Scenario
from app.core.state_engine import (
    EndReason,
    TurnResult,
    apply_turn,
    call_outcome,
    must_step_in,
    start_call,
)
from app.core.tagger import Tagger, TurnContext
from app.infra.logging import log_event
from app.llm.base import Message

logger = logging.getLogger(__name__)

# docs/02 section 4: a filler by 700 ms, and never more than 1.2 s unsaid after that.
FILLER_AFTER_S = 0.7
FILLER_GAP_S = 1.2
MAX_ERRORS_IN_A_ROW = 3
NO_TAGS = TurnTags(events=[])


@dataclass(frozen=True)
class Speech:
    text: str
    kind: Literal["filler", "reply"]


class CallSession:
    def __init__(
        self,
        call_id: str,
        scenario: Scenario,
        lang: str,
        *,
        tagger: Tagger,
        persona: Persona,
        rubric: Rubric,
        lines: FixedLines,
        emit: Callable[[SseEvent], object],
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.call_id = call_id
        self.scenario = scenario
        self.state = start_call(scenario.engine_rules(), rubric)
        self.history: list[Message] = []
        # Set when the call should end after what turn() yielded has been spoken.
        self.ended: EndReason | None = None
        self.outcome: Outcome | None = None
        self._lang = lang
        self._tagger = tagger
        self._persona = persona
        self._rubric = rubric
        self._lines = lines
        self._emit_event = emit
        self._clock = clock
        self._started = clock()
        self._idx = -1  # last turn number used
        self._unscored = ""  # words of a turn cancelled before they were scored
        self._can_cut: int | None = None  # turn number of the reply an interruption would cut
        self._errors = 0  # replies in a row that failed

    def start(self) -> None:
        """The transport speaks the disclosure and scenario.opening_line; this records them."""
        started = {
            "scenario_id": self.scenario.id,
            "lang": self._lang,
            "call_number": 1,  # memory between calls comes with S9
            "memory_snapshot_summary": None,
        }
        self._emit("call.started", started)
        self._emit_state("disclosure")
        self._emit_trust(delta=0.0, reasons=())
        self.history.append(Message("assistant", self.scenario.opening_line))
        self._emit_fixed(self.scenario.opening_line)

    def listening(self) -> None:
        """Meena has finished speaking, as far as the transport can tell."""
        if self.ended is None and self.outcome is None:
            self._emit_state("listening")

    async def turn(self, text: str) -> AsyncGenerator[Speech]:
        """What to say to one trainee turn, as it is ready. Then check `ended`.

        Close or cancel this before the next turn starts; both stop the model calls.
        """
        started = self._clock()
        self._can_cut = None
        said: list[str] = []
        latency_ms = 0
        fillers = self._fillers()
        filler_used = False
        try:
            async with aclosing(self._reply(text)) as replies:
                while True:
                    # A task, so that waiting for a filler does not cancel the model.
                    step = asyncio.ensure_future(anext(replies, None))
                    try:
                        wait = FILLER_GAP_S if filler_used else FILLER_AFTER_S
                        while not said and not (await asyncio.wait({step}, timeout=wait))[0]:
                            filler_used, wait = True, FILLER_GAP_S
                            yield Speech(next(fillers), "filler")
                        line = await step
                    finally:
                        if not step.done():
                            step.cancel()
                            await asyncio.wait({step})
                    if line is None:
                        break
                    if not said:
                        latency_ms = round((self._clock() - started) * 1000)
                        self._idx += 1
                        self._can_cut = self._idx
                        self._emit_state("speaking")
                    if line.source == "filter_trip":
                        self._flag("filter_trip")
                    said.append(line.text)
                    delta = line.text if len(said) == 1 else f" {line.text}"
                    self._emit("turn.meena.delta", {"idx": self._idx, "text_delta": delta})
                    yield Speech(line.text, "reply")
        finally:
            if said:  # also when cancelled: she remembers what she had started to say
                self.history.append(Message("assistant", " ".join(said)))
        if said:
            self._emit_completed(" ".join(said), latency_ms, filler_used)

    def interrupted(self, heard: str, duration_ms: int) -> None:
        """The trainee spoke over her: remember only what was heard. Cancel turn() first."""
        if self._can_cut is None:
            return  # only a filler, a fixed line or an earlier reply was playing
        idx, self._can_cut = self._can_cut, None
        self.history.pop()
        if heard.strip():
            self.history.append(Message("assistant", heard.strip()))
        self._emit(
            "turn.interrupted",
            {
                "idx": idx,
                "truncated_text": heard.strip(),
                "duration_until_interrupt_ms": max(0, duration_ms),
            },
        )

    def finish(self, end: EndReason) -> Outcome:
        """Label the call and tell the console. Safe to call again; the first reason stands."""
        if self.outcome is None:
            self.outcome = call_outcome(self.state, end)
            if line := closing_line(self._lines, end):
                self._emit_fixed(line)
            self._emit_state({"pause": "paused", "error": "error"}.get(end, "ended"))
            completed = {
                "outcome": self.outcome,
                "duration_s": max(0, round(self._clock() - self._started)),
                "report_url": f"/report/{self.call_id}",
            }
            self._emit("call.completed", completed)
            log_event(logger, "call.finished", end=end, outcome=self.outcome, turns=self.state.turn)
        return self.outcome

    async def _reply(self, text: str) -> AsyncGenerator[Line]:
        """Meena's words, once the turn is scored. Any failure still gives a line, or sets `ended`.

        She prepares her reply while the tagger works, from the trust before this turn. Nothing
        is spoken until the tags are in, or have timed out, so that code can still step in.
        """
        try:
            said = self._hear(text)
            if said is None:
                return
            guess = apply_turn(self.state, NO_TAGS, self._rubric)
            history = [*self.history, Message("user", said)]
            async with aclosing(self._ahead(guess, history)) as prepared:
                await anext(prepared)  # started, before the tagger can use up the rate limit
                result = await self._score(said)
                if result is None:
                    return
                redo = must_step_in(result, guess)
                if not redo:
                    # She voices the concern of the guess, whatever the new trust would allow.
                    self.state = replace(result.state, concerns=guess.state.concerns)
                    async for line in self._checked(prepared):
                        yield line
            log_event(logger, "session.turn_scored", reply_redone=redo)
            if redo and self.ended is None:
                fresh = self._persona.reply(
                    self.scenario, self.state, result.directive, self.history
                )
                async with aclosing(fresh):
                    async for line in self._checked(fresh):
                        yield line
            if result.directive == "end_call" and self.ended is None:
                self.ended = "meena_ended"
        except Exception:
            logger.exception("session.turn_error")
            self._unscored = ""  # answered below, so not part of the next turn
            if not self._failed():
                yield Line(self._lines.bad_line, "error")

    async def _checked(self, lines: AsyncGenerator[Line | None]) -> AsyncGenerator[Line]:
        """Counts failures. Stops, with `ended` set, at the last one allowed."""
        async for line in lines:
            if line is None:
                continue
            if line.source == "error" and self._failed():
                return
            if line.source == "model":
                self._errors = 0
            yield line

    async def _ahead(
        self, guess: TurnResult, history: list[Message]
    ) -> AsyncGenerator[Line | None]:
        """Her reply, made in the background. The first item is None: the request has started."""
        ready = asyncio.Queue[Line | None]()

        async def prepare() -> None:
            reply = self._persona.reply(self.scenario, guess.state, guess.directive, history)
            try:
                async with aclosing(reply):
                    async for line in reply:
                        ready.put_nowait(line)
            finally:
                ready.put_nowait(None)

        task = asyncio.create_task(prepare())
        try:
            await asyncio.sleep(0)
            yield None
            while (line := await ready.get()) is not None:
                yield line
            await task  # raises if it crashed
        finally:
            task.cancel()
            await asyncio.wait({task})

    def _hear(self, text: str) -> str | None:
        """What the trainee has said this turn; None when they asked to pause."""
        if not self._unscored:
            self._idx += 1
        # A turn cut off before scoring was the start of this one: score them together, once.
        said = f"{self._unscored} {text}".strip()
        self._unscored = said
        self._emit("turn.user", {"idx": self._idx, "text": said, "lang": self._lang})
        if wants_pause(text):
            self._pause()
            return None
        return said

    async def _score(self, said: str) -> TurnResult | None:
        """Apply the turn to the state; None when the tagger heard a request to pause."""
        self._emit_state("thinking")
        last = self.history[-1] if self.history else None
        context = TurnContext(
            self.state.trust,
            self.state.stance,
            last.text if last and last.role == "assistant" else "",
        )
        tagging = await self._tagger.tag(said, context)
        if tagging.tags.safety.pause_request:
            self._pause()
            return None
        result = apply_turn(self.state, tagging.tags, self._rubric)
        self.state = result.state
        self._unscored = ""
        self.history.append(Message("user", said))
        checks = [FactCheck(fact_id=c.fact_id, stance=c.stance) for c in tagging.tags.fact_claims]
        self._emit(
            "turn.tags",
            {
                "idx": self._idx,
                "events": list(result.events),
                "fact_checks": checks,
                "promises": tagging.tags.promises,
            },
        )
        self._emit_trust(result.delta, result.reason_codes)
        if any(event.code == "OUT_OF_SCOPE_ADVICE" for event in result.events):
            self._flag("oos_advice")
        return result

    def _pause(self) -> None:
        self._flag("pause")
        self.ended = "pause"

    def _failed(self) -> bool:
        """Count a failed reply. True when the call should end instead of trying again."""
        self._errors += 1
        log_event(logger, "session.reply_failed", level=logging.WARNING, in_a_row=self._errors)
        if self._errors >= MAX_ERRORS_IN_A_ROW:
            self.ended = "error"
        return self.ended == "error"

    def _fillers(self) -> Iterator[str]:
        """In turn, starting with a different one each time. The model timeouts end the wait."""
        start = self.state.turn % len(self._lines.filler)
        return cycle([*self._lines.filler[start:], *self._lines.filler[:start]])

    def _emit_state(self, state: str) -> None:
        self._emit("state.changed", {"state": state})

    def _emit_trust(self, delta: float, reasons: tuple[str, ...]) -> None:
        trust = {
            "trust": self.state.trust,
            "stance": self.state.stance,
            "delta": delta,
            "reason_codes": list(reasons),
        }
        self._emit("trust.changed", trust)

    def _emit_fixed(self, text: str) -> None:
        self._idx += 1
        self._emit_completed(text, latency_ms=0, filler_used=False)

    def _emit_completed(self, text: str, latency_ms: int, filler_used: bool) -> None:
        completed = {
            "idx": self._idx,
            "text": text,
            "latency_ms": latency_ms,
            "interrupted": False,  # an interruption is always reported by turn.interrupted
            "filler_used": filler_used,
        }
        self._emit("turn.meena.completed", completed)

    def _flag(self, kind: str) -> None:
        log_event(logger, "safety.flag", level=logging.WARNING, kind=kind)
        self._emit("safety.flag", {"kind": kind, "idx": self._idx})

    def _emit(self, kind: str, data: Mapping[str, object]) -> None:
        event = {"v": 1, "call_id": self.call_id, "ts": datetime.now(UTC), "type": kind}
        try:
            self._emit_event(SSE_EVENT.validate_python({**event, "data": data}))
        except Exception:  # the console must never break the call
            logger.exception("session.event_error")


def closing_line(lines: FixedLines, end: EndReason) -> str | None:
    """The fixed last line for this ending. None: Meena said goodbye, or nobody is listening."""
    return {
        "pause": lines.pause_exit,
        "time_limit": lines.time_close,
        "idle": lines.time_close,
        "error": lines.system_trouble,
    }.get(end)
