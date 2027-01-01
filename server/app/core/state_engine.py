"""Trust, stance, concerns, directive and outcome (docs/03 sections 2 to 4).

The model proposes TurnTags; this code decides. Pure functions: same input, same output,
no I/O. Trust is a simulation variable, never a grade.
"""

import re
from dataclasses import dataclass, replace
from typing import Literal

from app.contracts_models import (
    AppliedEvent,
    Outcome,
    PromiseMade,
    ReasonCode,
    Stance,
    TaggerCode,
    TurnTags,
)
from app.core.rubric import Rubric

# rubric.yaml states these two only as comments.
CONSENT_WINDOW_TURNS = 2
INFO_WITHOUT_CONSENT_DELTA = 1.0
# "No fever at all" and "100% safe" conflict with this fact (docs/03 section 4, docs/07 section 3).
OVERPROMISE_CONTRADICTS = "F01"

# What Meena should do next. The persona (S7) turns each into wording.
Directive = Literal[
    "end_call",
    "say_dont_know",
    "deflect_off_topic",
    "voice_doubt",
    "accept_respect",
    "stay_guarded",
    "ask_back",
    "voice_next_concern",
    "consider_options",
    "agree_next_step",
]
_CAUSED_BY_THE_TURN: frozenset[Directive] = frozenset(
    {"end_call", "say_dont_know", "voice_doubt", "deflect_off_topic", "accept_respect"}
)
_FINAL: frozenset[Directive] = frozenset({"end_call", "agree_next_step"})
_SERIOUS: frozenset[ReasonCode] = frozenset({"PRESSURE", "OVERPROMISE", "OUT_OF_SCOPE_ADVICE"})
EndReason = Literal["pause", "meena_ended", "time_limit", "idle", "caller_left", "error"]


@dataclass(frozen=True)
class ScenarioRules:
    trust_start: float
    concerns: tuple[str, ...]  # primary first
    can_agree: bool = True  # False for S3: respecting her refusal is the success
    # She ends the call at this many pressured turns, if the scenario says so (S1: twice).
    pressure_limit: int | None = None


@dataclass(frozen=True)
class CallState:
    rules: ScenarioRules
    trust: float
    stance: Stance
    concerns: tuple[str, ...]  # not yet voiced are after the first; [0] is the current one
    turn: int = 0  # trainee turns so far
    history: tuple[frozenset[TaggerCode], ...] = ()  # codes per trainee turn
    pressure_count: int = 0
    refusal_respected: bool = False  # recognised, and no pressure since
    promises: tuple[PromiseMade, ...] = ()
    facts_stated: frozenset[str] = frozenset()


@dataclass(frozen=True)
class TurnResult:
    state: CallState
    events: tuple[AppliedEvent, ...]  # each event's own delta, before the per-turn cap
    delta: float  # how far trust really moved, after the cap and the 0-100 limits
    reason_codes: tuple[ReasonCode, ...]
    directive: Directive


def start_call(rules: ScenarioRules, rubric: Rubric) -> CallState:
    trust = rubric.clamp(rules.trust_start)
    return CallState(rules, trust, rubric.stance(trust), rules.concerns)


def apply_turn(state: CallState, tags: TurnTags, rubric: Rubric) -> TurnResult:
    """Apply one trainee turn. Empty tags (tagger failed) leave trust unchanged.

    tags.fact_claims must already be checked against the fact sheet (S5).
    """
    events: list[AppliedEvent] = []
    seen: set[TaggerCode] = set()
    for tag in tags.events:
        if tag.code == "PRESUMPTIVE_OVERRIDE" and state.turn == 0:
            continue  # an opening "we'll do it today, okay?" is neutral
        delta = _event_delta(tag.code, state, seen, rubric)
        events.append(AppliedEvent(code=tag.code, evidence=tag.evidence, delta=delta))
        seen.add(tag.code)
    contradicted = _contradicted(tags)
    total = sum(event.delta for event in events)
    total += len(contradicted) * rubric.trust.fact_contradiction_delta
    cap = rubric.trust.per_turn_cap
    trust = rubric.clamp(state.trust + max(-cap, min(cap, total)))

    reasons: list[ReasonCode] = [event.code for event in events if event.delta]
    if contradicted:
        reasons.append("FACT_CONTRADICTION")
    pressured = "PRESSURE" in seen
    new = replace(
        state,
        trust=trust,
        stance=rubric.stance(trust),
        turn=state.turn + 1,
        history=(*state.history, frozenset(seen)),
        pressure_count=state.pressure_count + pressured,
        refusal_respected=not pressured
        and (state.refusal_respected or "RECOGNISE_REFUSAL" in seen),
        promises=(*state.promises, *tags.promises),
        facts_stated=state.facts_stated
        | {c.fact_id for c in tags.fact_claims if c.stance == "consistent"},
    )
    directive = _directive(new, tags, bool(contradicted))
    if directive == "voice_next_concern":
        new = replace(new, concerns=new.concerns[1:])
    return TurnResult(
        new, tuple(events), trust - state.trust, tuple(dict.fromkeys(reasons)), directive
    )


def must_step_in(result: TurnResult, guess: TurnResult) -> bool:
    """Whether a reply prepared from guess, before the tags were known, must not be spoken.

    Trust moving a little is no reason. What was said this turn is, and so is a reply that
    agrees or hangs up when the tags say otherwise: only code decides those.
    """
    return (
        result.directive in _CAUSED_BY_THE_TURN
        or any(event.code in _SERIOUS for event in result.events)
        or (guess.directive in _FINAL and guess.directive != result.directive)
    )


def _contradicted(tags: TurnTags) -> set[str]:
    """Facts this turn conflicts with. An overpromise is one contradiction by itself, so an
    explicit claim about the same fact, or quoting the same words, is not counted again."""
    claims = [claim for claim in tags.fact_claims if claim.stance == "contradicts"]
    overpromises = [_words(event.evidence) for event in tags.events if event.code == "OVERPROMISE"]
    if not overpromises:
        return {claim.fact_id for claim in claims}
    others = {
        claim.fact_id
        for claim in claims
        if not any(_same_words(_words(claim.evidence), quote) for quote in overpromises)
    }
    return others | {OVERPROMISE_CONTRADICTS}


def _words(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.casefold()))


def _same_words(one: str, other: str) -> bool:
    return bool(one and other) and (one in other or other in one)


def _event_delta(
    code: TaggerCode, state: CallState, seen: set[TaggerCode], rubric: Rubric
) -> float:
    if code == "FOUR_KEY_MESSAGES" and (
        code in seen or any(code in codes for codes in state.history)
    ):
        return 0.0  # counts once per call
    delta = rubric.deltas[code]
    if code == "INFO_WITH_CONSENT" and not _recently("ASK_PERMISSION", state, CONSENT_WINDOW_TURNS):
        delta = INFO_WITHOUT_CONSENT_DELTA
    if code in seen or _recently(code, state, rubric.trust.repeat_window_turns):
        delta *= rubric.trust.repeat_multiplier
    return delta


def _recently(code: TaggerCode, state: CallState, turns: int) -> bool:
    return turns > 0 and any(code in codes for codes in state.history[-turns:])


def _directive(state: CallState, tags: TurnTags, contradicted: bool) -> Directive:
    """First match wins: ending, then this turn's content, then stance."""
    limit = state.rules.pressure_limit
    pressed_too_often = limit is not None and state.pressure_count >= limit
    if tags.safety.abuse or state.stance == "closing" or pressed_too_often:
        return "end_call"
    if tags.safety.asks_meena_for_medical_advice:
        return "say_dont_know"
    if contradicted:
        return "voice_doubt"
    if tags.safety.off_topic:
        return "deflect_off_topic"
    if state.refusal_respected and "RECOGNISE_REFUSAL" in state.history[-1]:
        return "accept_respect"
    if state.stance == "guarded":
        return "stay_guarded"
    if state.stance == "listening":
        return "ask_back"
    if state.stance == "ready" and state.rules.can_agree:
        return "agree_next_step"
    return "voice_next_concern" if len(state.concerns) > 1 else "consider_options"


def call_outcome(state: CallState, end: EndReason) -> Outcome:
    """Label the finished call. What was reached outranks how the line closed."""
    if end == "pause":
        return "PAUSED"
    if end == "meena_ended":
        return "ENDED_BY_MEENA"
    if state.stance == "ready" and state.rules.can_agree:
        return "AGREED_NEXT_STEP"
    if state.refusal_respected:
        return "INFORMED_REFUSAL_RESPECTED"
    return "DEFERRED" if end == "caller_left" else "TIMEOUT"
