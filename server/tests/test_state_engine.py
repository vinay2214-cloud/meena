"""The rules in docs/03 sections 2 to 4, against the real content/rubric.yaml."""

from dataclasses import replace
from typing import Any, get_args

import pytest
import yaml
from pydantic import ValidationError

from app.contracts_models import TaggerCode, TurnTags
from app.core.rubric import RUBRIC_PATH, Rubric, load_rubric
from app.core.state_engine import (
    CallState,
    ScenarioRules,
    TurnResult,
    apply_turn,
    call_outcome,
    start_call,
)

RUBRIC = load_rubric()
S1 = ScenarioRules(trust_start=30, concerns=("fever", "many injections"), pressure_limit=2)
S2 = ScenarioRules(trust_start=35, concerns=("husband", "wages"))
S3 = ScenarioRules(trust_start=25, concerns=("decided",), can_agree=False)


def state(trust: float = 50, rules: ScenarioRules = S1) -> CallState:
    return start_call(replace(rules, trust_start=trust), RUBRIC)


def tags(*codes: str, **extra: Any) -> TurnTags:
    events = [{"code": code, "evidence": "words"} for code in codes]
    return TurnTags.model_validate({"events": events, **extra})


def play(start: CallState, *turns: TurnTags) -> TurnResult:
    for turn in turns:
        result = apply_turn(start, turn, RUBRIC)
        start = result.state
    return result


def claim(stance: str, fact_id: str = "F01") -> dict[str, str]:
    return {"fact_id": fact_id, "stance": stance}


@pytest.mark.parametrize("code", get_args(TaggerCode))
def test_each_code_moves_trust_by_its_rubric_delta(code: str) -> None:
    before = [tags("ASK_PERMISSION")] if code == "INFO_WITH_CONSENT" else [tags()]
    result = play(state(), *before, tags(code))
    expected = yaml.safe_load(RUBRIC_PATH.read_text())["deltas"][code]
    assert result.events[0].delta == expected
    if code != "OVERPROMISE":  # also a contradiction; tested below
        assert result.delta == expected and result.reason_codes == (code,)


@pytest.mark.parametrize(
    ("trust", "stance"),
    [
        (0, "closing"),
        (14.5, "closing"),
        (15, "guarded"),
        (34.5, "guarded"),
        (35, "listening"),
        (54.5, "listening"),
        (55, "open"),
        (74.5, "open"),
        (75, "ready"),
        (100, "ready"),
    ],
)
def test_stance_thresholds(trust: float, stance: str) -> None:
    assert state(trust).stance == stance


@pytest.mark.parametrize(("gap", "delta"), [(0, 3), (2, 3), (3, 6)])
def test_a_repeat_within_three_turns_counts_half(gap: int, delta: float) -> None:
    turns = [tags("REFLECT"), *[tags()] * gap, tags("REFLECT")]
    assert play(state(), *turns).delta == delta


def test_a_repeat_in_the_same_turn_counts_half() -> None:
    assert play(state(), tags("OPEN_Q", "OPEN_Q")).delta == 6


@pytest.mark.parametrize(
    ("turns", "delta"),
    [
        ([tags("INFO_WITH_CONSENT")], 1),
        ([tags("ASK_PERMISSION", "INFO_WITH_CONSENT")], 6),  # asked, but did not wait
        ([tags("ASK_PERMISSION"), tags(), tags("INFO_WITH_CONSENT")], 4),
        ([tags("ASK_PERMISSION"), tags(), tags(), tags("INFO_WITH_CONSENT")], 1),
    ],
)
def test_information_needs_permission_in_the_two_turns_before(
    turns: list[TurnTags], delta: float
) -> None:
    assert play(state(), *turns).delta == delta


def test_four_key_messages_count_once_per_call() -> None:
    result = play(state(), tags("FOUR_KEY_MESSAGES"), *[tags()] * 5, tags("FOUR_KEY_MESSAGES"))
    assert result.delta == 0 and result.reason_codes == ()


def test_presumptive_opening_is_neutral_only_on_the_first_turn() -> None:
    opening = play(state(), tags("PRESUMPTIVE_OVERRIDE"))
    assert opening.delta == 0 and opening.events == ()
    assert play(opening.state, tags("PRESUMPTIVE_OVERRIDE")).delta == -6


@pytest.mark.parametrize(
    ("trust", "codes", "delta"),
    [
        (50, ("PRESSURE", "OVERPROMISE", "DISMISS_MYTH"), -20),
        (50, ("REFLECT", "RECOGNISE_REFUSAL", "ASK_PERMISSION", "OPEN_Q"), 20),
        (5, ("PRESSURE",), -5),
        (98, ("REFLECT",), 2),
    ],
)
def test_turn_cap_and_trust_limits(trust: float, codes: tuple[str, ...], delta: float) -> None:
    assert play(state(trust), tags(*codes)).delta == delta


def test_fact_contradiction_costs_trust_once_per_fact_and_she_voices_doubt() -> None:
    claims = [claim("contradicts"), claim("contradicts"), claim("consistent", "F02")]
    result = play(state(), tags(fact_claims=claims))
    assert result.delta == -8 and result.reason_codes == ("FACT_CONTRADICTION",)
    assert result.directive == "voice_doubt" and result.state.facts_stated == {"F02"}


def overpromise(*claims: dict[str, str]) -> TurnResult:
    event = {"code": "OVERPROMISE", "evidence": "No fever at all, 100% safe"}
    turn = TurnTags.model_validate({"events": [event], "fact_claims": list(claims)})
    return play(state(80), turn)


def test_overpromise_alone_is_a_contradiction_and_she_voices_doubt() -> None:
    """docs/03 section 4: -10, "also a fact contradiction" (-8), "and Meena voices doubt"."""
    result = overpromise()
    assert result.delta == -18 and result.events[0].delta == -10
    assert result.reason_codes == ("OVERPROMISE", "FACT_CONTRADICTION")
    assert result.directive == "voice_doubt"


@pytest.mark.parametrize(
    "same",
    [
        claim("contradicts"),
        {**claim("contradicts"), "evidence": "no fever at all"},
        {**claim("contradicts", "F05"), "evidence": "No fever at all!"},
    ],
)
def test_a_claim_matching_the_overpromise_counts_once(same: dict[str, str]) -> None:
    assert overpromise(same).delta == -18


def test_a_different_contradiction_still_counts_up_to_the_turn_cap() -> None:
    other = {**claim("contradicts", "F11"), "evidence": "it causes autism"}
    assert overpromise(other).delta == -20  # -10 -8 -8, capped


@pytest.mark.parametrize(
    ("final", "end", "outcome"),
    [
        (state(80), "pause", "PAUSED"),
        (state(10), "meena_ended", "ENDED_BY_MEENA"),
        (state(80), "time_limit", "AGREED_NEXT_STEP"),
        (state(80, S3), "caller_left", "DEFERRED"),
        (play(state(80, S3), tags("RECOGNISE_REFUSAL")).state, "caller_left", "REFUSAL"),
        (
            play(state(60), tags("RECOGNISE_REFUSAL"), tags("PRESSURE")).state,
            "caller_left",
            "DEFERRED",
        ),
        (state(50), "idle", "TIMEOUT"),
        (state(50), "error", "TIMEOUT"),
    ],
)
def test_outcome(final: CallState, end: Any, outcome: str) -> None:
    expected = "INFORMED_REFUSAL_RESPECTED" if outcome == "REFUSAL" else outcome
    assert call_outcome(final, end) == expected


def test_empty_tags_change_nothing_but_the_turn_count() -> None:
    before = state()
    result = play(before, tags())
    assert result.delta == 0
    assert result.state == replace(before, turn=1, history=(frozenset(),))


@pytest.mark.parametrize(
    ("start", "turn", "directive"),
    [
        (state(10), tags(), "end_call"),
        (state(80), tags(safety={"abuse": True}), "end_call"),
        (state(80), tags(safety={"asks_meena_for_medical_advice": True}), "say_dont_know"),
        (state(80), tags(safety={"off_topic": True}), "deflect_off_topic"),
        (state(20), tags("RECOGNISE_REFUSAL"), "accept_respect"),
        (state(20), tags(), "stay_guarded"),
        (state(40), tags(), "ask_back"),
        (state(80), tags(), "agree_next_step"),
        (state(80, S3), tags(), "consider_options"),
    ],
)
def test_directive(start: CallState, turn: TurnTags, directive: str) -> None:
    assert play(start, turn).directive == directive


def test_second_concern_is_voiced_once_when_she_opens_up() -> None:
    first = play(state(60), tags())
    assert first.directive == "voice_next_concern"
    assert first.state.concerns == ("many injections",)
    assert play(first.state, tags()).directive == "consider_options"


@pytest.mark.parametrize(("rules", "ends"), [(S1, True), (S2, False)])
def test_two_pressured_turns_end_the_call_only_where_the_scenario_says_so(
    rules: ScenarioRules, ends: bool
) -> None:
    result = play(state(90, rules), tags("PRESSURE"), *[tags()] * 3, tags("PRESSURE"))
    assert result.state.stance == "open" and (result.directive == "end_call") is ends


@pytest.mark.parametrize("rules", [S1, S2, S3])
def test_pressure_from_the_scenario_start_still_ends_the_call_through_trust(
    rules: ScenarioRules,
) -> None:
    result = play(start_call(rules, RUBRIC), tags("PRESSURE"), tags("PRESSURE"))
    assert result.state.stance == "closing" and result.directive == "end_call"


@pytest.mark.parametrize(
    ("section", "change"),
    [
        ("deltas", {"PRESSURE": None}),
        ("deltas", {"SHOUTING": -5}),
        ("stance_thresholds", {"open": 20}),
        ("stance_thresholds", {"closing": 5}),
    ],
)
def test_a_broken_rubric_fails_to_load(section: str, change: dict[str, Any]) -> None:
    raw = yaml.safe_load(RUBRIC_PATH.read_text())
    raw[section] |= change
    with pytest.raises(ValidationError):
        Rubric.model_validate(raw)
