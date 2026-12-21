"""Typed settings read once from the environment at startup."""

import os
import re
from collections.abc import Mapping
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

_HOST = re.compile(r"[A-Za-z0-9.-]+(:\d+)?")


class Settings(BaseModel):
    # hide_input_in_errors: a startup error must not print the auth token.
    model_config = ConfigDict(frozen=True, extra="ignore", hide_input_in_errors=True)

    twilio_auth_token: SecretStr = Field(min_length=1)
    public_host: str
    kill_switch: bool = False
    max_call_seconds: float = Field(default=240, gt=0)
    relay_idle_seconds: float = Field(default=20, gt=0)
    sse_max_connections: int = Field(default=20, gt=0)
    sse_max_seconds: float = Field(default=600, gt=0)

    @field_validator("public_host")
    @classmethod
    def _bare_host(cls, value: str) -> str:
        if not _HOST.fullmatch(value):
            raise ValueError("PUBLIC_HOST must be a bare domain: no scheme, path or spaces")
        return value

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Self:
        source = os.environ if env is None else env
        return cls.model_validate({key.lower(): value.strip() for key, value in source.items()})
