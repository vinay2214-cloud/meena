"""Provider-neutral LLM interface. Everything outside app/llm depends on this, never on an SDK.

Model output is untrusted text: callers validate it before it can affect state or speech.
"""

import asyncio
from collections.abc import AsyncGenerator, AsyncIterator, Mapping
from dataclasses import asdict, dataclass
from typing import Any, Literal, Protocol

Role = Literal["user", "assistant"]
Failure = Literal["timeout", "unavailable", "blocked", "empty", "rate_limited"]


@dataclass(frozen=True)
class Usage:
    """Billed tokens; output includes any thinking tokens."""

    input_tokens: int
    output_tokens: int


@dataclass(frozen=True)
class Cause:
    """Why a provider call failed, in codes that are safe to log. Never provider text."""

    error: str | None = None  # exception class
    http_status: int | None = None
    code: str | None = None  # the provider's own error code, such as NOT_FOUND
    finish_reason: str | None = None


class LLMError(Exception):
    """The only exception an LLMClient raises, so callers have one path to a fixed line.

    Carries a reason and the tokens billed so far, if known. Never provider text, which can
    quote the prompt.
    """

    def __init__(
        self, reason: Failure, usage: Usage | None = None, cause: Cause | None = None
    ) -> None:
        super().__init__(reason)
        self.reason: Failure = reason
        self.usage = usage
        self.cause = cause or Cause()

    @property
    def refused(self) -> bool:
        """We or the provider said no (4xx): the same request would fail again."""
        return self.reason == "rate_limited" or 400 <= (self.cause.http_status or 0) < 500


class LLMRejectedError(Exception):
    """The provider refuses our key or model, so no call can work. Stops startup."""


@dataclass(frozen=True)
class Message:
    role: Role
    text: str


@dataclass(frozen=True)
class LLMRequest:
    system: str
    messages: tuple[Message, ...]
    max_output_tokens: int
    temperature: float = 0.0
    json_schema: Mapping[str, Any] | None = None  # ask for JSON; the caller still validates


@dataclass(frozen=True)
class LLMReply:
    """A whole reply from generate(), or one piece of it from stream()."""

    text: str
    usage: Usage | None = None  # in a stream, the latest running total
    finish_reason: str | None = None  # in a stream, on the last piece


class LLMClient(Protocol):
    async def generate(self, request: LLMRequest, *, timeout_s: float) -> LLMReply:
        """The whole reply, never empty, within timeout_s."""
        ...

    def stream(self, request: LLMRequest, *, timeout_s: float) -> AsyncGenerator[LLMReply]:
        """Pieces as they arrive. timeout_s bounds each wait: the first piece and every gap.

        Close it (contextlib.aclosing) when stopping early, so the provider stops generating.

        May fail after some pieces were already yielded (and spoken).
        """
        ...

    async def verify(self) -> None:
        """Raises LLMRejectedError if the key or model is refused. Free, and generates nothing.

        Any other failure raises LLMError: the provider may be back by the first call.
        """
        ...

    async def aclose(self) -> None: ...


def failure_fields(
    reason: str, usage: Usage | None = None, cause: Cause | None = None
) -> dict[str, object]:
    """What to log about a failed model call: codes and counts, never any text."""
    return {
        "reason": reason,
        **asdict(cause or Cause()),
        "input_tokens": usage.input_tokens if usage else None,
        "output_tokens": usage.output_tokens if usage else None,
    }


async def next_piece[T](pieces: AsyncIterator[T], timeout_s: float) -> T | None:
    """The next item, or None at the end. Raises TimeoutError after timeout_s."""
    async with asyncio.timeout(timeout_s):
        return await anext(pieces, None)
