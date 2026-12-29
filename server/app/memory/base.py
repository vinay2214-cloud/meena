"""What Meena remembers about a caller between calls (docs/02 section 6).

Adapters (SQLite by default, Twilio Conversation Memory optional) implement MemoryStore.
caller_key is HMAC_SHA256(MEMORY_KEY, phone number or browser identity); never a raw number.
"""

from typing import Annotated, Literal, Protocol

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.contracts_models import Outcome, Stance

PromiseStatus = Literal["open", "kept", "broken", "unknown"]
Trait = Annotated[str, Field(pattern=r"^[a-z][a-z_]{0,39}$")]  # e.g. felt_pressured


class _Memory(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class PromiseMemory(_Memory):
    text: str = Field(max_length=120)
    made_at: AwareDatetime
    status: PromiseStatus = "open"
    due_hint: Annotated[str, Field(max_length=40)] | None = None


class MemorySnapshot(_Memory):
    calls_count: int = Field(default=0, ge=0)
    last_outcome: Outcome | None = None
    last_stance: Stance | None = None
    traits: tuple[Trait, ...] = ()
    promises: tuple[PromiseMemory, ...] = ()
    last_concern: str | None = None
    last_summary: str | None = None


class MemoryStore(Protocol):
    async def load(self, caller_key: str, scenario_id: str) -> MemorySnapshot: ...

    async def save(self, caller_key: str, snapshot: MemorySnapshot) -> None: ...

    async def forget(self, caller_key: str) -> None: ...
