"""Gemini adapter for LLMClient, on the google-genai SDK."""

import asyncio
from collections.abc import AsyncGenerator, AsyncIterator, Mapping
from contextlib import aclosing
from typing import Any

from google import genai
from google.genai import types

from app.llm.base import LLMError, LLMReply, LLMRequest, Usage, next_piece

_ROLES = {"user": "user", "assistant": "model"}
# Any other finish reason means the provider cut the reply: safety, recitation, malformed.
_NORMAL_FINISH = {None, types.FinishReason.STOP, types.FinishReason.MAX_TOKENS}
# Not in the SDK's list of supported response_json_schema keywords; the caller checks them.
_UNSUPPORTED = {"default", "maxLength", "minLength", "pattern"}


class GeminiClient:
    """Timeouts use asyncio, not HttpOptions.timeout, so they also bound connecting and
    streaming gaps. The SDK does not retry unless told to; the caller decides on retries.
    """

    def __init__(self, client: genai.Client, model: str) -> None:
        self._client = client
        self._model = model

    async def generate(self, request: LLMRequest, *, timeout_s: float) -> LLMReply:
        try:
            async with asyncio.timeout(timeout_s):
                response = await self._client.aio.models.generate_content(
                    model=self._model, contents=_contents(request), config=_config(request)
                )
            reply = _reply(response)
        except Exception as exc:
            raise _as_llm_error(exc) from exc
        if not reply.text.strip():
            raise LLMError("empty")
        return reply

    async def stream(self, request: LLMRequest, *, timeout_s: float) -> AsyncGenerator[LLMReply]:
        pieces: AsyncIterator[types.GenerateContentResponse] | None = None
        spoke = False
        try:
            async with asyncio.timeout(timeout_s):
                pieces = await self._client.aio.models.generate_content_stream(
                    model=self._model, contents=_contents(request), config=_config(request)
                )
            while (response := await next_piece(pieces, timeout_s)) is not None:
                reply = _reply(response)
                spoke = spoke or bool(reply.text.strip())
                if reply.text or reply.usage:
                    yield reply
            if not spoke:
                raise LLMError("empty")
        except Exception as exc:
            raise _as_llm_error(exc) from exc
        finally:
            # Runs on every exit, barge-in included, so the provider stops generating.
            if isinstance(pieces, AsyncGenerator):
                async with aclosing(pieces):
                    await _drop_connection(pieces)

    async def aclose(self) -> None:
        await self._client.aio.aclose()


async def _drop_connection(pieces: AsyncGenerator[types.GenerateContentResponse]) -> None:
    """Close the HTTP response now.

    aclose() ends only the SDK's outer generator. The inner ones, which own the connection,
    sit in a reference cycle and close whenever the garbage collector next runs. Cancelling a
    pending read unwinds all of them. A finished or cancelled stream ends the loop at once.
    """
    while True:
        read = asyncio.ensure_future(anext(pieces, None))
        await asyncio.sleep(0)  # start the read, or the cancel would never reach the SDK
        read.cancel()
        await asyncio.wait({read})
        if read.cancelled() or read.exception() or read.result() is None:
            return


def _contents(request: LLMRequest) -> list[types.Content]:
    return [
        types.Content(role=_ROLES[message.role], parts=[types.Part(text=message.text)])
        for message in request.messages
    ]


def _config(request: LLMRequest) -> types.GenerateContentConfig:
    schema = request.json_schema
    return types.GenerateContentConfig(
        system_instruction=request.system,
        temperature=request.temperature,
        max_output_tokens=request.max_output_tokens,
        response_mime_type=None if schema is None else "application/json",
        response_json_schema=None if schema is None else _supported(schema),
    )


def _supported(node: Any) -> Any:
    """The schema without keywords Gemini does not list. Field names are never touched."""
    if isinstance(node, list):
        return [_supported(item) for item in node]
    if not isinstance(node, Mapping):
        return node
    return {
        key: {name: _supported(sub) for name, sub in value.items()}
        if key in {"properties", "$defs"}
        else _supported(value)
        for key, value in node.items()
        if key not in _UNSUPPORTED
    }


def _reply(response: types.GenerateContentResponse) -> LLMReply:
    if response.prompt_feedback and response.prompt_feedback.block_reason:
        raise LLMError("blocked")
    if response.candidates and response.candidates[0].finish_reason not in _NORMAL_FINISH:
        raise LLMError("blocked")
    meta = response.usage_metadata
    if meta is None:
        return LLMReply(response.text or "")
    output = (meta.candidates_token_count or 0) + (meta.thoughts_token_count or 0)
    return LLMReply(response.text or "", Usage(meta.prompt_token_count or 0, output))


def _as_llm_error(exc: Exception) -> LLMError:
    """Every provider failure becomes an LLMError, so no caller is left without a fallback."""
    if isinstance(exc, LLMError):
        return exc
    return LLMError("timeout" if isinstance(exc, TimeoutError) else "unavailable")
