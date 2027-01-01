"""The Gemini adapter against a stubbed SDK, and the fake client other tests use."""

import asyncio
import json
import re
import socket
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import aclosing
from pathlib import Path
from typing import Any, cast

import pytest
from google import genai
from google.genai import errors, types

from app.infra.limits import SlidingWindowLimiter
from app.infra.settings import GEMINI_MODEL, Settings
from app.llm.base import (
    Cause,
    LLMClient,
    LLMError,
    LLMRejectedError,
    LLMReply,
    LLMRequest,
    Message,
    Usage,
)
from app.llm.factory import create_llm_client
from app.llm.gemini_client import GeminiClient
from app.llm.rate_limit import RateLimitedClient
from tests.conftest import ENV
from tests.fakes import HANG, FakeLLM

REQUEST = LLMRequest("Be Meena.", (Message("user", "Hi"), Message("assistant", "Yes?")), 80, 0.7)
APP = Path(__file__).parents[1] / "app"
GONE = {"error": {"status": "NOT_FOUND", "message": "caller said private words"}}
SDK_ERROR = errors.ServerError(503, {"error": {"message": "caller said private words"}})


def piece(text: str | None, finish: str | None = None, **extra: Any) -> Any:
    parts = [] if text is None else [{"text": text}]
    candidate = {"content": {"role": "model", "parts": parts}, "finish_reason": finish}
    return types.GenerateContentResponse.model_validate({"candidates": [candidate], **extra})


class StubSdk:
    """Stands in for genai.Client: client.aio.models.generate_content[_stream]."""

    def __init__(self, *steps: Any) -> None:
        self.steps = steps
        self.aio = self.models = self
        self.kwargs: dict[str, Any] = {}
        self.closed = False

    async def _play(self) -> AsyncIterator[Any]:
        try:
            for step in self.steps:
                if isinstance(step, Exception):
                    raise step
                if step is HANG:
                    await asyncio.Event().wait()
                yield step
        finally:
            self.closed = True

    async def generate_content(self, **kwargs: Any) -> Any:
        self.kwargs = kwargs
        return await anext(self._play())

    async def get(self, **_kwargs: Any) -> Any:
        return await anext(self._play())

    async def generate_content_stream(self, **kwargs: Any) -> AsyncIterator[Any]:
        self.kwargs = kwargs
        return self._play()


def gemini(*steps: Any) -> tuple[GeminiClient, StubSdk]:
    sdk = StubSdk(*steps)
    return GeminiClient(cast(genai.Client, sdk), "test-model"), sdk


async def collect(client: LLMClient, timeout_s: float = 1) -> list[LLMReply]:
    return [reply async for reply in client.stream(REQUEST, timeout_s=timeout_s)]


async def generate(client: LLMClient, timeout_s: float = 1) -> LLMReply:
    return await client.generate(REQUEST, timeout_s=timeout_s)


def test_generate_maps_request_and_usage() -> None:
    meta = {"prompt_token_count": 9, "candidates_token_count": 3, "thoughts_token_count": 2}
    client, sdk = gemini(piece('{"events": []}', "STOP", usage_metadata=meta))
    schema = {"type": "object"}
    request = LLMRequest(REQUEST.system, REQUEST.messages, 80, json_schema=schema)
    reply = asyncio.run(client.generate(request, timeout_s=1))
    assert reply == LLMReply('{"events": []}', Usage(input_tokens=9, output_tokens=5), "STOP")
    config = sdk.kwargs["config"]
    assert sdk.kwargs["model"] == "test-model"
    assert [content.role for content in sdk.kwargs["contents"]] == ["user", "model"]
    assert config.system_instruction == "Be Meena." and config.max_output_tokens == 80
    assert config.response_mime_type == "application/json"
    assert config.response_json_schema == schema


def test_stream_yields_pieces_in_order_and_asks_for_plain_text() -> None:
    client, sdk = gemini(piece("He had "), piece("fever."), piece(None, "STOP"))
    assert [reply.text for reply in asyncio.run(collect(client))] == ["He had ", "fever.", ""]
    assert sdk.kwargs["config"].response_mime_type is None
    assert sdk.kwargs["config"].temperature == 0.7


@pytest.mark.parametrize("call", [generate, collect])
@pytest.mark.parametrize(
    ("step", "reason"),
    [
        (HANG, "timeout"),
        (SDK_ERROR, "unavailable"),
        (OSError("no route"), "unavailable"),
        (piece("Take ", "SAFETY"), "blocked"),
        (piece(None, prompt_feedback={"block_reason": "SAFETY"}), "blocked"),
        (piece(" ", "STOP"), "empty"),
        (piece(None, "MAX_TOKENS"), "empty"),
    ],
)
def test_every_failure_is_an_llm_error_without_provider_text(
    call: Callable[[LLMClient, float], Awaitable[object]], step: Any, reason: str
) -> None:
    async def run() -> None:
        await call(gemini(step)[0], 0.02)

    with pytest.raises(LLMError) as caught:
        asyncio.run(run())
    assert caught.value.reason == str(caught.value) == reason


META = {"prompt_token_count": 9, "candidates_token_count": 0, "thoughts_token_count": 2}


@pytest.mark.parametrize("call", [generate, collect])
@pytest.mark.parametrize(
    "steps",
    [
        [piece(None, "MAX_TOKENS", usage_metadata=META)],
        [piece("Take ", "SAFETY", usage_metadata=META)],
        [piece(None, prompt_feedback={"block_reason": "SAFETY"}, usage_metadata=META)],
    ],
)
def test_empty_and_blocked_replies_still_report_their_tokens(
    call: Callable[[LLMClient], Awaitable[object]], steps: list[Any]
) -> None:
    async def run() -> None:
        await call(gemini(*steps)[0])

    with pytest.raises(LLMError) as caught:
        asyncio.run(run())
    assert caught.value.usage == Usage(9, 2)


@pytest.mark.parametrize("last", [HANG, SDK_ERROR, piece("Take ", "SAFETY")])
def test_a_stream_that_breaks_reports_the_tokens_seen_so_far(last: Any) -> None:
    client, _ = gemini(piece("He had ", usage_metadata=META), last)
    with pytest.raises(LLMError) as caught:
        asyncio.run(collect(client, 0.02))
    assert caught.value.usage == Usage(9, 2)


@pytest.mark.parametrize("call", [generate, collect])
def test_the_sdk_may_not_send_follow_up_requests(
    call: Callable[[LLMClient], Awaitable[object]],
) -> None:
    client, sdk = gemini(piece("Yes.", "STOP"))

    async def run() -> None:
        await call(client)

    asyncio.run(run())
    assert sdk.kwargs["config"].automatic_continuation is False


# The SDK's own aiohttp session class; our strict settings would fail the request on it.
@pytest.mark.filterwarnings("ignore:Inheritance class AiohttpClientSession:DeprecationWarning")
def test_a_refused_connection_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    """The real SDK against a closed local port; nothing leaves the machine."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    monkeypatch.setenv("GOOGLE_GEMINI_BASE_URL", f"http://127.0.0.1:{port}")

    async def run() -> None:
        client = create_llm_client(Settings.from_env(ENV))
        try:
            await generate(client, 0.9)
        finally:
            await client.aclose()

    with pytest.raises(LLMError, match="unavailable"):  # "timeout" means the SDK was waiting
        asyncio.run(run())


@pytest.mark.parametrize("call", [generate, collect])
@pytest.mark.parametrize(
    ("step", "cause"),
    [
        (errors.ClientError(404, GONE), Cause("ClientError", 404, "NOT_FOUND")),
        (errors.ClientError(429, {"status": "x" * 50}), Cause("ClientError", 429)),
        (OSError("caller said private words"), Cause("OSError")),
        (piece(None, "MAX_TOKENS"), Cause(finish_reason="MAX_TOKENS")),
        (piece("Take ", "SAFETY"), Cause(finish_reason="SAFETY")),
    ],
)
def test_an_error_says_why_in_codes_only(
    call: Callable[[LLMClient], Awaitable[object]], step: Any, cause: Cause
) -> None:
    async def run() -> None:
        await call(gemini(step)[0])

    with pytest.raises(LLMError) as caught:
        asyncio.run(run())
    assert caught.value.cause == cause and "private" not in str(caught.value)


@pytest.mark.parametrize(
    ("step", "error"),
    [
        (errors.ClientError(404, GONE), "404 NOT_FOUND"),
        (errors.ClientError(400, {"error": {"status": "INVALID_ARGUMENT"}}), "400"),
        (types.Model(supported_actions=["embedContent"]), "cannot generate text"),
    ],
)
def test_a_refused_key_or_model_is_rejected(step: Any, error: str) -> None:
    with pytest.raises(LLMRejectedError) as caught:
        asyncio.run(gemini(step)[0].verify())
    assert error in str(caught.value)
    assert "GEMINI_MODEL='test-model'" in str(caught.value)


@pytest.mark.parametrize("step", [errors.ClientError(429, {}), SDK_ERROR, OSError()])
def test_an_outage_is_not_a_rejection(step: Any) -> None:
    with pytest.raises(LLMError):
        asyncio.run(gemini(step)[0].verify())


def test_an_accepted_model_passes() -> None:
    asyncio.run(gemini(types.Model(supported_actions=["generateContent"]))[0].verify())


def test_a_stall_mid_stream_times_out_after_the_first_piece() -> None:
    client, sdk = gemini(piece("He had "), HANG)
    heard: list[str] = []

    async def run() -> None:
        async for reply in client.stream(REQUEST, timeout_s=0.02):
            heard.append(reply.text)

    with pytest.raises(LLMError, match="timeout"):
        asyncio.run(run())
    assert heard == ["He had "] and sdk.closed


def test_cancelling_a_stream_closes_it_and_stays_a_cancellation() -> None:
    client, sdk = gemini(piece("He had "), HANG)

    async def run() -> None:
        task = asyncio.create_task(collect(client, 5))
        await asyncio.sleep(0.01)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert sdk.closed

    asyncio.run(run())


# The SDK's own aiohttp session class; our strict settings would fail the request on it.
@pytest.mark.filterwarnings("ignore:Inheritance class AiohttpClientSession:DeprecationWarning")
def test_stopping_early_drops_the_real_sdk_connection_at_once() -> None:
    """The real SDK against a local server that never stops talking; nothing leaves the machine."""

    async def run() -> None:
        dropped = asyncio.Event()

        async def endless(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
            await reader.readuntil(b"\r\n\r\n")
            writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\n\r\n")
            text = {"candidates": [{"content": {"role": "model", "parts": [{"text": "Hmm. "}]}}]}
            event = f"data: {json.dumps(text)}\r\n\r\n".encode()
            try:
                while True:
                    writer.write(event)
                    await writer.drain()
                    await asyncio.sleep(0.01)
            except OSError:
                dropped.set()
            finally:
                writer.close()

        server = await asyncio.start_server(endless, "127.0.0.1", 0)
        url = f"http://127.0.0.1:{server.sockets[0].getsockname()[1]}"
        client = GeminiClient(
            genai.Client(api_key="not-a-key", http_options=types.HttpOptions(base_url=url)), "m"
        )
        try:
            async with aclosing(client.stream(REQUEST, timeout_s=2)) as replies:
                assert (await anext(replies)).text == "Hmm. "
            async with asyncio.timeout(0.5):
                await dropped.wait()
        finally:
            await client.aclose()
            server.close()

    asyncio.run(run())


def test_fake_client_scripts_replies_failures_and_hangs() -> None:
    fake = FakeLLM(["He had ", "fever."], [LLMError("unavailable")], [HANG])
    assert asyncio.run(generate(fake)).text == "He had fever."
    for reason in ("unavailable", "timeout"):
        with pytest.raises(LLMError, match=reason):
            asyncio.run(collect(fake, 0.01))
    assert fake.requests == [REQUEST] * 3


@pytest.mark.parametrize(
    ("env", "expected"),
    [({}, GEMINI_MODEL), ({"GEMINI_MODEL": ""}, GEMINI_MODEL), ({"GEMINI_MODEL": "x"}, "x")],
)
def test_model_is_pinned_unless_overridden(env: dict[str, str], expected: str) -> None:
    settings = Settings.from_env(ENV | env)
    assert settings.gemini_model == expected
    client = create_llm_client(settings)  # built offline
    assert isinstance(client, RateLimitedClient) and client._limiter.limit == 12


def test_model_name_and_sdk_import_each_live_in_one_place() -> None:
    files = {p: p.read_text() for p in APP.rglob("*.py") if not p.name.startswith("._")}
    named = [p.name for p, text in files.items() if re.search(r"[\"']gemini-\d", text)]
    importing = {p.parent.name for p, text in files.items() if "from google" in text}
    assert named == ["settings.py"] and importing == {"llm"}


def test_every_request_counts_and_the_limit_rolls() -> None:
    now = [0.0]
    fake = FakeLLM(["a"], ["b"], ["c"])
    client = RateLimitedClient(fake, SlidingWindowLimiter(2, 60, clock=lambda: now[0]))

    async def run() -> None:
        await generate(client)
        await collect(client)
        for call in (generate, collect):
            with pytest.raises(LLMError) as caught:
                await call(client)
            assert caught.value.reason == "rate_limited" and caught.value.refused
        assert len(fake.requests) == 2
        now[0] = 60.0
        await generate(client)

    asyncio.run(run())
