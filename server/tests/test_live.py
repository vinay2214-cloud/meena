"""Opt-in: calls the real model through the same code a phone call uses. Never runs in CI.

    make live        # needs GEMINI_API_KEY in .env; about 3 requests

Prints finish reasons, token counts and times, never the key.
"""

import asyncio
import os
import time
from collections.abc import AsyncGenerator

import pytest

from app.content import load_fixed_lines
from app.core.facts import load_facts
from app.core.persona import Persona
from app.core.rubric import load_rubric
from app.core.scenario import load_scenarios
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

    def _show(self, name: str, reply: LLMReply) -> None:
        seconds = time.monotonic() - self._started
        print(f"\n{name}: finish={reply.finish_reason} {reply.usage} after {seconds:.2f} s")

    async def generate(self, request: LLMRequest, *, timeout_s: float) -> LLMReply:
        try:
            reply = await self._client.generate(request, timeout_s=timeout_s)
        except LLMError as error:
            print("\ngenerate failed:", failure_fields(error.reason, error.usage, error.cause))
            raise
        self._show("generate", reply)
        return reply

    async def stream(self, request: LLMRequest, *, timeout_s: float) -> AsyncGenerator[LLMReply]:
        try:
            async for reply in self._client.stream(request, timeout_s=timeout_s):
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
