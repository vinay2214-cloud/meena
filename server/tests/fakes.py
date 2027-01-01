"""Scripted LLM client for tests. Nothing here, or in any test, reaches a real model."""

import asyncio
from collections.abc import AsyncGenerator, Iterable

from app.llm.base import LLMError, LLMReply, LLMRequest

HANG = object()  # script step: never answer, so the caller's timeout or cancel must act
Step = str | LLMError | object


class FakeLLM:
    """Each call takes the next script: text pieces, ending early on an LLMError or HANG."""

    def __init__(self, *scripts: Iterable[Step]) -> None:
        self._scripts = [list(script) for script in scripts]
        self.requests: list[LLMRequest] = []
        self.cancelled = 0

    async def generate(self, request: LLMRequest, *, timeout_s: float) -> LLMReply:
        pieces = [piece.text async for piece in self.stream(request, timeout_s=timeout_s)]
        return LLMReply("".join(pieces))

    async def stream(self, request: LLMRequest, *, timeout_s: float) -> AsyncGenerator[LLMReply]:
        self.requests.append(request)
        for step in self._scripts.pop(0):
            if isinstance(step, LLMError):
                raise step
            if isinstance(step, str):
                yield LLMReply(step)
                continue
            try:
                async with asyncio.timeout(timeout_s):
                    await asyncio.Event().wait()
            except TimeoutError as exc:
                raise LLMError("timeout") from exc
            except asyncio.CancelledError:
                self.cancelled += 1
                raise

    async def verify(self) -> None:
        pass

    async def aclose(self) -> None:
        pass


class CallLLM(FakeLLM):
    """For whole turns, where tagger and persona run at once: each has its own scripts."""

    def __init__(self, tagger: Iterable[Iterable[Step]], persona: Iterable[Iterable[Step]]) -> None:
        self.tagger = FakeLLM(*tagger)
        self.persona = FakeLLM(*persona)

    def stream(self, request: LLMRequest, *, timeout_s: float) -> AsyncGenerator[LLMReply]:
        part = self.tagger if request.json_schema else self.persona
        return part.stream(request, timeout_s=timeout_s)


class SteadyLLM(FakeLLM):
    """Never runs out: labels nothing, and always answers with the same words."""

    REPLY = "I see."

    async def stream(self, request: LLMRequest, *, timeout_s: float) -> AsyncGenerator[LLMReply]:
        self.requests.append(request)
        yield LLMReply('{"events": []}' if request.json_schema else self.REPLY)
