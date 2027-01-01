"""Opt-in: calls the real model through the same code a phone call uses. Never runs in CI.

    make live        # needs GEMINI_API_KEY in .env; about 25 requests, two minutes

Prints finish reasons, token counts and times, never the key.
"""

import asyncio
import os
import statistics
import time
from collections.abc import AsyncGenerator

import pytest

from app.content import load_fixed_lines
from app.core.facts import load_facts
from app.core.persona import Persona
from app.core.rubric import load_rubric
from app.core.scenario import load_scenarios
from app.core.session import CallSession
from app.core.state_engine import start_call
from app.core.tagger import Tagger, TurnContext
from app.infra.settings import Settings
from app.llm.base import LLMClient, LLMError, LLMReply, LLMRequest, Message, failure_fields
from app.llm.factory import create_llm_client
from tests.conftest import ENV

pytestmark = [
    pytest.mark.skipif(
        os.environ.get("RUN_LIVE") != "1" or not os.environ.get("GEMINI_API_KEY"),
        reason="set RUN_LIVE=1 and GEMINI_API_KEY to call the real model",
    ),
    # The SDK's own aiohttp session class; our strict settings would fail the request on it.
    pytest.mark.filterwarnings("ignore:Inheritance class AiohttpClientSession:DeprecationWarning"),
]
S1 = load_scenarios()["S1"]
TURN = "May I ask what worried you last time?"


class Printing:
    """The real client, printing what each call cost."""

    def __init__(self, client: LLMClient) -> None:
        self._client = client
        self._started = time.monotonic()
        self.spans: dict[str, tuple[float, float]] = {}  # each kind's latest request

    def _show(self, name: str, reply: LLMReply) -> None:
        seconds = time.monotonic() - self._started
        print(f"\n{name}: finish={reply.finish_reason} {reply.usage} after {seconds:.2f} s")

    async def generate(self, request: LLMRequest, *, timeout_s: float) -> LLMReply:
        start = time.monotonic()
        try:
            reply = await self._client.generate(request, timeout_s=timeout_s)
        except LLMError as error:
            print("\ngenerate failed:", failure_fields(error.reason, error.usage, error.cause))
            raise
        self.spans["generate"] = (start, time.monotonic())
        self._show("generate", reply)
        return reply

    async def stream(self, request: LLMRequest, *, timeout_s: float) -> AsyncGenerator[LLMReply]:
        start = time.monotonic()
        try:
            async for reply in self._client.stream(request, timeout_s=timeout_s):
                self.spans["stream"] = (start, time.monotonic())
                self._show("stream", reply)
                yield reply
        except LLMError as error:
            print("\nstream failed:", failure_fields(error.reason, error.usage, error.cause))
            raise

    async def verify(self) -> None:
        await self._client.verify()

    async def aclose(self) -> None:
        await self._client.aclose()


def live() -> tuple[Settings, Printing]:
    chosen = {key: os.environ.get(key, "") for key in ("GEMINI_API_KEY", "GEMINI_MODEL")}
    settings = Settings.from_env(ENV | chosen)
    print("\nmodel:", settings.gemini_model)
    return settings, Printing(create_llm_client(settings))


def test_live_tagger_gives_valid_tags_in_time() -> None:
    async def run() -> None:
        _, client = live()
        try:
            await client.verify()
            context = TurnContext(S1.trust_start, "guarded", S1.opening_line)
            tagging = await Tagger(client, load_facts()).tag(TURN, context)
        finally:
            await client.aclose()
        assert tagging.ok  # false if the JSON did not fit the schema, or came too late
        print("codes:", [event.code for event in tagging.tags.events])

    asyncio.run(run())


def test_live_persona_speaks_for_herself() -> None:
    async def run() -> None:
        settings, client = live()
        persona = Persona(client, load_fixed_lines(), timeout_s=settings.llm_timeout_ms / 1000)
        state = start_call(S1.engine_rules(), load_rubric())
        history = [Message("assistant", S1.opening_line), Message("user", TURN)]
        try:
            lines = [line async for line in persona.reply(S1, state, "ask_back", history)]
        finally:
            await client.aclose()
        assert lines and all(line.source == "model" and line.text for line in lines)

    asyncio.run(run())


TURNS = [
    "Hello Meena, thank you for picking up.",
    "May I ask what worried you last time?",
    "That sounds like a hard night for you both.",
    "Who helps you at home when he is unwell?",
    "What did your husband say about it?",
    "I understand, losing a day of wages is hard.",
    "What would make the next visit easier for you?",
    "Would it help if I spoke with your husband too?",
    "Take your time, there is no hurry to decide today.",
    "Is there anything else you would like to ask me?",
]
TURN_EVERY_S = 11  # two requests a turn, kept under our own limit of 12 a minute


def test_live_answer_times() -> None:
    """Whole turns through CallSession. Prints the times; slow answers do not fail the test."""

    async def run() -> None:
        settings, client = live()
        seconds: list[float] = []
        fallbacks = untagged = parallel = 0
        tagger = Tagger(client, load_facts())
        timeout_s = settings.llm_timeout_ms / 1000
        session = CallSession(
            "live", S1, "en-IN", tagger=tagger, rubric=load_rubric(), lines=load_fixed_lines(),
            persona=Persona(client, load_fixed_lines(), timeout_s=timeout_s), emit=lambda _e: None,
        )  # fmt: skip
        session.start()
        try:
            for text in TURNS:
                client.spans.clear()
                started = time.monotonic()
                answered = None
                async for speech in session.turn(text):
                    if speech.kind == "reply" and answered is None:
                        answered = time.monotonic() - started
                        fallbacks += speech.text == load_fixed_lines().bad_line
                assert answered is not None and session.ended is None
                seconds.append(answered)
                tag, reply = client.spans.get("generate"), client.spans.get("stream")
                untagged += tag is None
                parallel += bool(tag and reply and tag[0] < reply[1] and reply[0] < tag[1])
                await asyncio.sleep(max(0, TURN_EVERY_S - (time.monotonic() - started)))
        finally:
            await client.aclose()
        print("\nanswer times:", " ".join(f"{s:.1f}" for s in seconds))
        under = sum(s < 3 for s in seconds)
        print(
            f"p50 {statistics.median(seconds):.2f} s, worst {max(seconds):.2f} s, "
            f"{under} of {len(seconds)} under 3 s, {fallbacks} fallback lines, "
            f"{untagged} without tags; tagger ran in parallel on {parallel} turns"
        )
        assert parallel

    asyncio.run(run())
