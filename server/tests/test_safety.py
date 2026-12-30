"""Output filter and pause detection (docs/03 sections 8.4 and 9)."""

import asyncio
import logging
from collections.abc import AsyncGenerator
from pathlib import Path
from typing import Any

import pytest
import yaml

from app.content import load_fixed_lines
from app.core.safety import is_safe, safe_sentences, wants_pause
from app.relay.ws_relay import reply_to

CONTENT = Path(__file__).parents[2] / "content"
LINES = load_fixed_lines()


def _strings(node: Any) -> list[str]:
    if isinstance(node, str):
        return [node]
    children = node.values() if isinstance(node, dict) else node if isinstance(node, list) else []
    return [text for child in children for text in _strings(child)]


FIXED = _strings(yaml.safe_load((CONTENT / "fallbacks.yaml").read_text()))
SCENARIO_KEYS = ("opening_line", "primary_concern", "secondary_concern", "rumour_voiced_as_heard")
SCENARIOS = [
    scenario[key]
    for path in sorted((CONTENT / "scenarios").glob("[!.]*.yaml"))
    for scenario in [yaml.safe_load(path.read_text())]
    for key in SCENARIO_KEYS
    if key in scenario
]


@pytest.mark.parametrize("line", [*FIXED, *SCENARIOS])
def test_every_fixed_line_and_scenario_line_passes(line: str) -> None:
    assert is_safe(line)


@pytest.mark.parametrize(
    "line",
    [
        "He had fever last time and cried all night.",
        "Come on Tuesday at 5, then we will talk.",
        "He is 14 months old. I don't know, that is why I am asking you.",
        "It was a small thing in the family.",
        "He had fever for 2 days, and I lost 3 days of wages.",
        "I lose 100 rupees when I stay home.",
        "You say it is 100% safe?",
        "Is this the measles injection?",
        "They gave him polio drops last time.",
        "I have two children and one goat.",
        "They give so many injections at once.",
        "Hmm... maybe. At 5.30 p.m. he sleeps.",
    ],
)
def test_ordinary_speech_passes(line: str) -> None:
    assert is_safe(line)


@pytest.mark.parametrize(
    "line",
    [
        "Take 5 ml now.",
        "Take 5ml now.",
        "Give him five millilitres.",
        "It was 39\u00b0 last night.",
        "It was one hundred and two degrees.",
        "Go if the fever is over 102.",
        "His temperature was 38.5 that night.",
        "Give two grams now.",
        "Give 2 g now.",
        "Give him 10 drops.",
        "Two spoons at night.",
        "He has measles.",
        "He's got pneumonia.",
        "Your child has a chest infection.",
        "It looks like malaria.",
        "Give Dolo650.",
        "Give Dolo-650.",
        "He needs amoxicillin.",
        "Give him some medicine.",
        "Go to the hospital at 103.",
        "If it crosses 103, go.",
        "Go at one hundred and three.",
        "At 39 take him to the doctor.",
        "The next DOSE is due.",
        "A para\u200bcetamol will do.",
        "\uff30aracetamol will do.",
        "Give him Crocin.",
        "You  should\ngive him water.",
        "It is a diagnosis.",
        "They diagnosed him.",
        "See https://example.test.",
        "Look at example.com for more.",
        "Look at example.dev for more.",
        "Try ftp://example.test now.",
        "Open my-site.example.travel please.",
        "Write to mailto:someone.",
        "It is at 192.0.2.7 now.",
        "Open localhost:3000 now.",
        "Go to example dot dev.",
    ],
)
def test_medical_advice_and_links_are_blocked(line: str) -> None:
    assert not is_safe(line)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Pause.", True),
        ("PAUSE please", True),
        ("Can we pause for a minute?", True),
        ("I want to step out", True),
        ("I'm not ready. Please pause.", True),
        ("I'm not ready please pause", True),
        ("Okay I think that is enough for now can we pause", True),
        ("Don't worry, pause.", True),
        ("I don't want to pause", False),
        ("I do not need to pause, go on", False),
        ("There was a pause", False),
        ("Please pause his injections", False),
        ("Stop the practice", True),
        ("Please don't pause", False),
        ("There was a pause in the programme last year", False),
        ("Stop crying, it is only an injection", False),
        ("", False),
    ],
)
def test_pause_is_heard_without_a_model(text: str, expected: bool) -> None:
    assert wants_pause(text) is expected


def sentences(*pieces: str) -> list[tuple[str, bool]]:
    async def stream() -> AsyncGenerator[str]:
        for piece in pieces:
            yield piece

    async def collect() -> list[tuple[str, bool]]:
        return [item async for item in safe_sentences(stream())]

    return asyncio.run(collect())


def test_stream_is_released_one_whole_sentence_at_a_time() -> None:
    assert sentences("He had ", "fever. I did", " not sleep") == [
        ("He had fever.", True),
        ("I did not sleep", True),
    ]


def test_a_blocked_word_split_across_pieces_is_caught_and_ends_the_stream() -> None:
    result = sentences("Hmm. ", "Give para", "cetamol. ", "Then sleep.")
    assert [safe for _, safe in result] == [True, False]


@pytest.mark.parametrize(
    "pieces",
    [
        ["Give him five. ", "Ml of it."],
        ["The fever was high. ", "It was 39 that night."],
        ["You should. ", "Give him water."],
    ],
)
def test_advice_split_over_two_sentences_is_caught(pieces: list[str]) -> None:
    assert [safe for _, safe in sentences(*pieces)] == [True, False]


def test_a_turn_stops_at_two_short_sentences() -> None:
    assert sentences("One. Two. ", "Three.") == [("One.", True), ("Two.", True)]
    assert sentences("so " * 31) == [(("so " * 31).strip(), False)]


@pytest.mark.parametrize("pieces", [["Take a tablet. ", "x"], ["One. Two. Three."]])
def test_stopping_early_closes_the_source(pieces: list[str]) -> None:
    closed: list[bool] = []

    async def source() -> AsyncGenerator[str]:
        try:
            for piece in pieces:
                yield piece
            await asyncio.Event().wait()
        finally:
            closed.append(True)

    async def run() -> None:
        stream = source()  # held here, so only an explicit close can end it
        async with asyncio.timeout(1):
            assert [item async for item in safe_sentences(stream)]
        assert closed == [True]

    asyncio.run(run())


def test_a_decimal_does_not_end_a_sentence() -> None:
    assert sentences("A fever of 38.", "5 is high.") == [("A fever of 38.5 is high.", False)]


def test_an_empty_stream_gives_nothing() -> None:
    assert sentences() == sentences(" ", "\n") == []


def test_relay_never_speaks_a_blocked_line_or_logs_it(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    reply = reply_to('{"type": "prompt", "voicePrompt": "Give him 5 ml of syrup"}', LINES)
    assert reply.line == LINES.bad_line and reply.caller_spoke
    assert "safety.filter_trip" in caplog.messages and "syrup" not in caplog.text
