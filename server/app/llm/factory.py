"""Builds the configured LLM client. The SDK is imported only when its provider is chosen."""

from app.infra.settings import Settings
from app.llm.base import LLMClient


def create_llm_client(settings: Settings) -> LLMClient:
    # Settings accepts only "gemini" until the optional Anthropic adapter exists (S12).
    from google import genai
    from google.genai import types

    from app.llm.gemini_client import GeminiClient

    client = genai.Client(
        api_key=settings.gemini_api_key.get_secret_value(),
        vertexai=False,
        # One attempt. Without this the SDK waits 1 to 10 s after a connection error and tries
        # again, which hides a fast failure from the caller until its timeout.
        http_options=types.HttpOptions(retry_options=types.HttpRetryOptions(attempts=1)),
    )
    return GeminiClient(client, settings.gemini_model)
