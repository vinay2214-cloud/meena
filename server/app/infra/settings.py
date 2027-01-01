"""Typed settings read once from the environment at startup."""

import os
import re
from collections.abc import Mapping
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

_HOST = re.compile(r"[A-Za-z0-9.-]+(:\d+)?")
_ORIGIN = re.compile(r"https?://[a-z0-9.-]+(:\d+)?")

# The one place the Gemini model is named. GEMINI_MODEL overrides it when set.
GEMINI_MODEL = "gemini-3.5-flash-lite"


class Settings(BaseModel):
    # hide_input_in_errors: a startup error must not print the auth token.
    model_config = ConfigDict(frozen=True, extra="ignore", hide_input_in_errors=True)

    twilio_auth_token: SecretStr = Field(min_length=1)
    # Browser calling. The patterns also reject the .env.example placeholders.
    twilio_account_sid: str = Field(pattern=r"^AC[0-9a-f]{32}$")
    twilio_api_key_sid: str = Field(pattern=r"^SK[0-9a-f]{32}$")
    twilio_api_key_secret: SecretStr = Field(min_length=1)
    twilio_twiml_app_sid: str = Field(pattern=r"^AP[0-9a-f]{32}$")
    public_host: str
    # HMAC key for stream keys and caller hashing. The .env.example placeholder is too short.
    memory_key: SecretStr = Field(min_length=32)
    llm_provider: Literal["gemini"] = "gemini"
    # The minimum length rejects the .env.example placeholder.
    gemini_api_key: SecretStr = Field(min_length=20)
    gemini_model: str = GEMINI_MODEL
    llm_timeout_ms: int = Field(default=4000, gt=0)
    # A little under the Gemini free tier's 15. Over it, calls fall back instead of sending.
    llm_requests_per_minute: int = Field(default=12, ge=1)
    kill_switch: bool = False
    max_call_seconds: float = Field(default=240, gt=0)
    relay_idle_seconds: float = Field(default=20, gt=0)
    sse_max_connections: int = Field(default=20, gt=0)
    sse_max_seconds: float = Field(default=600, gt=0)
    rate_limit_browser_calls_per_ip_hour: int = Field(default=3, ge=1)
    rate_limit_text_sessions_per_ip_hour: int = Field(default=10, ge=1)
    # Spend cap per calendar month in UTC. Read now, enforced in S11.
    monthly_budget_usd: float = Field(default=10, gt=0)
    # Browser origins allowed to read responses (CORS). Comma-separated in the environment.
    web_origins: tuple[str, ...] = ("http://localhost:3000",)
    # SQLite file; migrated at startup. ":memory:" keeps nothing (tests).
    database_path: str = Field(default="./meena.db", min_length=1)

    @field_validator("public_host")
    @classmethod
    def _bare_host(cls, value: str) -> str:
        if not _HOST.fullmatch(value):
            raise ValueError("PUBLIC_HOST must be a bare domain: no scheme, path or spaces")
        return value

    @field_validator("gemini_model")
    @classmethod
    def _blank_means_pinned(cls, value: str) -> str:
        return value or GEMINI_MODEL

    @field_validator("web_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return tuple(origin.strip() for origin in value.split(",") if origin.strip())
        return value

    @field_validator("web_origins")
    @classmethod
    def _exact_origins(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        # Browsers send lowercase scheme://host[:port]; anything else would never match.
        if not all(_ORIGIN.fullmatch(origin) for origin in value):
            raise ValueError("WEB_ORIGINS must list exact origins: no wildcard, path or slash")
        return value

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Self:
        source = os.environ if env is None else env
        return cls.model_validate({key.lower(): value.strip() for key, value in source.items()})
