"""Keeps every model request, retries included, under the provider's per-minute limit."""

import logging
from collections.abc import AsyncGenerator
from contextlib import aclosing

from app.infra.limits import SlidingWindowLimiter
from app.infra.logging import log_event
from app.llm.base import LLMClient, LLMError, LLMReply, LLMRequest

logger = logging.getLogger(__name__)


class RateLimitedClient:
    """An LLMClient that does not send a request over the limit, but fails at once.

    One per app, shared by all calls: the provider counts them together.
    """

    def __init__(self, client: LLMClient, limiter: SlidingWindowLimiter) -> None:
        self._client = client
        self._limiter = limiter

    def _take(self) -> None:
        if not self._limiter.allow("llm"):
            log_event(
                logger, "llm.rate_limited", level=logging.WARNING, per_minute=self._limiter.limit
            )
            raise LLMError("rate_limited")

    async def generate(self, request: LLMRequest, *, timeout_s: float) -> LLMReply:
        self._take()
        return await self._client.generate(request, timeout_s=timeout_s)

    async def stream(self, request: LLMRequest, *, timeout_s: float) -> AsyncGenerator[LLMReply]:
        self._take()
        async with aclosing(self._client.stream(request, timeout_s=timeout_s)) as replies:
            async for reply in replies:
                yield reply

    async def verify(self) -> None:
        await self._client.verify()  # looks the model up; not counted as a generate request

    async def aclose(self) -> None:
        await self._client.aclose()
