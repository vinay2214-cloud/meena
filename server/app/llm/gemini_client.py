"""Gemini adapter for LLMClient, on the google-genai SDK."""

import asyncio
import re
from collections.abc import AsyncGenerator, AsyncIterator, Mapping
from contextlib import aclosing
from typing import Any

from google import genai
from google.genai import errors, types

from app.llm.base import (
    Cause,
    Failure,
    LLMError,
    LLMRejectedError,
    LLMReply,
    LLMRequest,
    Usage,
    next_piece,
)

VERIFY_TIMEOUT_S = 10.0
_TRY_LATER = {408, 429}  # says nothing about the key or the model
# The SDK gives NOT_FOUND, or "Not Found" for a stream.
_CODE = re.compile(r"[A-Za-z_ ]{1,40}")
_ROLES = {"user": "user", "assistant": "model"}
# Any other finish reason means the provider cut the reply: safety, recitation, malformed.
_NORMAL_FINISH = {None, types.FinishReason.STOP, types.FinishReason.MAX_TOKENS}
# Not in the SDK's list of supported response_json_schema keywords; the caller checks them.
_UNSUPPORTED = {"default", "maxLength", "minLength", "pattern"}


class GeminiClient:
    """Timeouts use asyncio, not HttpOptions.timeout, so they also bound connecting and
    streaming gaps. The factory turns the SDK's own retries off; the caller decides on them.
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
            raise LLMError("empty", reply.usage, Cause(finish_reason=reply.finish_reason))
        return reply

    async def stream(self, request: LLMRequest, *, timeout_s: float) -> AsyncGenerator[LLMReply]:
        pieces: AsyncIterator[types.GenerateContentResponse] | None = None
        spoke = False
        usage: Usage | None = None  # the latest running total
        finish: str | None = None
        try:
            async with asyncio.timeout(timeout_s):
                pieces = await self._client.aio.models.generate_content_stream(
                    model=self._model, contents=_contents(request), config=_config(request)
                )
            while (response := await next_piece(pieces, timeout_s)) is not None:
                reply = _reply(response)
                usage = reply.usage or usage
                finish = reply.finish_reason or finish
                spoke = spoke or bool(reply.text.strip())
                if reply.text or reply.usage or reply.finish_reason:
                    yield reply
            if not spoke:
                raise LLMError("empty", cause=Cause(finish_reason=finish))
        except Exception as exc:
            raise _as_llm_error(exc, usage) from exc
        finally:
            # Runs on every exit, barge-in included, so the provider stops generating.
            if isinstance(pieces, AsyncGenerator):
                async with aclosing(pieces):
                    await _drop_connection(pieces)

    async def verify(self) -> None:
        try:
            async with asyncio.timeout(VERIFY_TIMEOUT_S):
                model = await self._client.aio.models.get(model=self._model)
        except errors.ClientError as exc:
            cause = _cause(exc)
            if exc.code in _TRY_LATER:
                raise LLMError("unavailable", cause=cause) from exc
            raise _rejected(self._model, f"{cause.http_status} {cause.code}") from None
        except Exception as exc:
            raise _as_llm_error(exc) from exc
        if model.supported_actions and "generateContent" not in model.supported_actions:
            raise _rejected(self._model, "it cannot generate text")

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
        # On by default, it would send, and bill, further requests past our cap and deadline.
        automatic_continuation=False,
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
    usage = None
    if meta := response.usage_metadata:
        output = (meta.candidates_token_count or 0) + (meta.thoughts_token_count or 0)
        usage = Usage(meta.prompt_token_count or 0, output)
    if response.prompt_feedback and (block := response.prompt_feedback.block_reason):
        raise LLMError("blocked", usage, Cause(finish_reason=f"PROMPT_{block.name}"))
    finish = response.candidates[0].finish_reason if response.candidates else None
    name = finish.name if finish else None
    if finish not in _NORMAL_FINISH:
        raise LLMError("blocked", usage, Cause(finish_reason=name))
    return LLMReply(response.text or "", usage, name)


def _as_llm_error(exc: Exception, usage: Usage | None = None) -> LLMError:
    """Every provider failure becomes an LLMError, so no caller is left without a fallback.

    usage: what earlier pieces of a stream reported, unless the error knows better.
    """
    if isinstance(exc, LLMError):
        return LLMError(exc.reason, exc.usage or usage, exc.cause)
    reason: Failure = "timeout" if isinstance(exc, TimeoutError) else "unavailable"
    return LLMError(reason, usage, _cause(exc))


def _cause(exc: Exception) -> Cause:
    """Codes only: the message of an SDK error can quote the prompt."""
    if not isinstance(exc, errors.APIError):
        return Cause(error=type(exc).__name__)
    code = str(exc.status or "")
    return Cause(type(exc).__name__, exc.code, code if _CODE.fullmatch(code) else None)


def _rejected(model: str, why: str) -> LLMRejectedError:
    return LLMRejectedError(
        f"Gemini rejected GEMINI_API_KEY or GEMINI_MODEL={model!r}: {why}. Fix them in .env; "
        "a blank GEMINI_MODEL uses the tested default."
    )
