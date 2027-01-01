"""Pydantic models for contracts/*.schema.json, the source of truth.

tests/test_contracts_models.py fails if these models and the schema differ in any field,
limit or enum value. Change the contract first, by PR, then this file.
"""

from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, TypeAdapter

# Codes the tagger may return; they mirror turn-tags.schema.json.
TaggerCode = Literal[
    "OPEN_Q",
    "AFFIRM",
    "REFLECT",
    "VALIDATE",
    "ASK_PERMISSION",
    "INFO_WITH_CONSENT",
    "CHECK_UNDERSTANDING",
    "ELICIT_DECISION_MAKERS",
    "ADDRESS_PRACTICAL",
    "RECOGNISE_REFUSAL",
    "SAFETY_NET",
    "FOUR_KEY_MESSAGES",
    "PRESSURE",
    "DISMISS_MYTH",
    "OVERPROMISE",
    "INFO_DUMP",
    "PRESUMPTIVE_OVERRIDE",
    "OUT_OF_SCOPE_ADVICE",
]
# Every reason trust can change. The extra codes are set by code, never by the tagger.
ReasonCode = Literal[
    TaggerCode,
    "FACT_CONTRADICTION",
    "MEMORY_LAST_CALL_AGREED_OR_DEFERRED",
    "MEMORY_FELT_PRESSURED",
    "MEMORY_BROKEN_PROMISE",
]
FactStance = Literal["consistent", "contradicts", "unrelated"]
CallState = Literal["disclosure", "listening", "thinking", "speaking", "paused", "ended", "error"]
Stance = Literal["closing", "guarded", "listening", "open", "ready"]
Outcome = Literal[
    "AGREED_NEXT_STEP",
    "DEFERRED",
    "INFORMED_REFUSAL_RESPECTED",
    "ENDED_BY_MEENA",
    "PAUSED",
    "TIMEOUT",
]
SafetyKind = Literal["filter_trip", "oos_advice", "pause"]

Count = Annotated[int, Field(ge=0)]
Usd = Annotated[float, Field(ge=0)]
ReportPath = Annotated[str, Field(pattern=r"^/[A-Za-z0-9_.-][A-Za-z0-9_./-]*$")]


class _Contract(BaseModel):
    # strict: "3" is not an integer in the contract, so it is not one here either.
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, allow_inf_nan=False)


class CallStartedData(_Contract):
    scenario_id: str
    lang: str
    call_number: int = Field(ge=1)
    memory_snapshot_summary: str | None


class StateChangedData(_Contract):
    state: CallState


class TurnUserData(_Contract):
    idx: Count
    text: str
    lang: str


class AppliedEvent(_Contract):
    code: ReasonCode
    evidence: str = Field(max_length=80)
    delta: float


class FactCheck(_Contract):
    fact_id: str = Field(pattern=r"^F[0-9]{2}$")
    stance: FactStance


class PromiseMade(_Contract):
    text: str = Field(max_length=120)
    due_hint: Annotated[str, Field(max_length=40)] | None = None


class TurnTagsData(_Contract):
    idx: Count
    events: list[AppliedEvent] = Field(max_length=6)
    fact_checks: list[FactCheck] = Field(max_length=4)
    promises: list[PromiseMade] = Field(max_length=3)


class TrustChangedData(_Contract):
    trust: float = Field(ge=0, le=100)
    stance: Stance
    delta: float
    reason_codes: list[ReasonCode]


class TurnMeenaDeltaData(_Contract):
    idx: Count
    text_delta: str


class TurnMeenaCompletedData(_Contract):
    idx: Count
    text: str
    latency_ms: Count
    interrupted: bool
    filler_used: bool


class TurnInterruptedData(_Contract):
    idx: Count
    truncated_text: str
    duration_until_interrupt_ms: Count


class SafetyFlagData(_Contract):
    kind: SafetyKind
    idx: Count


class CallCompletedData(_Contract):
    outcome: Outcome
    duration_s: Count
    report_url: ReportPath


class FeedbackReadyData(_Contract):
    report_url: ReportPath


class UsageUpdateData(_Contract):
    spent_usd: Usd
    cap_usd: Usd
    period: Literal["month"]
    status: Literal["ok", "warning", "exhausted"]


class Event[TypeT: str, DataT: _Contract](_Contract):
    v: Literal[1]
    call_id: str  # Twilio CallSid for voice calls; the text-twin session id (docs/05 §3)
    ts: AwareDatetime
    type: TypeT
    data: DataT


CallStarted = Event[Literal["call.started"], CallStartedData]
StateChanged = Event[Literal["state.changed"], StateChangedData]
TurnUser = Event[Literal["turn.user"], TurnUserData]
TurnTagsApplied = Event[Literal["turn.tags"], TurnTagsData]
TrustChanged = Event[Literal["trust.changed"], TrustChangedData]
TurnMeenaDelta = Event[Literal["turn.meena.delta"], TurnMeenaDeltaData]
TurnMeenaCompleted = Event[Literal["turn.meena.completed"], TurnMeenaCompletedData]
TurnInterrupted = Event[Literal["turn.interrupted"], TurnInterruptedData]
SafetyFlag = Event[Literal["safety.flag"], SafetyFlagData]
CallCompleted = Event[Literal["call.completed"], CallCompletedData]
FeedbackReady = Event[Literal["feedback.ready"], FeedbackReadyData]
UsageUpdate = Event[Literal["usage.update"], UsageUpdateData]

SseEvent = Annotated[
    CallStarted
    | StateChanged
    | TurnUser
    | TurnTagsApplied
    | TrustChanged
    | TurnMeenaDelta
    | TurnMeenaCompleted
    | TurnInterrupted
    | SafetyFlag
    | CallCompleted
    | FeedbackReady
    | UsageUpdate,
    Field(discriminator="type"),
]
SSE_EVENT: TypeAdapter[SseEvent] = TypeAdapter(SseEvent)


class VoiceTokenResponse(_Contract):
    """200 body of GET /api/voice/token; contracts/voice-token.schema.json."""

    token: str = Field(min_length=1)
    identity: str = Field(min_length=1)
    expires_at: AwareDatetime
    stream_key: str = Field(pattern=r"^[0-9a-f]{64}$")


class TextSessionRequest(_Contract):
    """Body of POST /api/text/session. Hindi and Telugu wait for the language benchmark (G1)."""

    scenario_id: str
    lang: Literal["en-IN"]


class TextSessionResponse(_Contract):
    """200 body of POST /api/text/session; contracts/text-session.schema.json."""

    session_id: str = Field(pattern=r"^txt_[0-9a-f]{32}$")
    expires_at: AwareDatetime
    disclosure: str = Field(min_length=1)
    browser_id: str = Field(pattern=r"^[0-9a-f]{32}\.[0-9a-f]{64}$")


# contracts/text-chat.schema.json: what the browser sends on /ws/text.
class UserText(_Contract):
    text: str = Field(min_length=1, max_length=500)


class Nothing(_Contract):
    pass


class Frame[TypeT: str, DataT: _Contract](_Contract):
    v: Literal[1]
    type: TypeT
    data: DataT


UserFrame = Annotated[
    Frame[Literal["user.message"], UserText]
    | Frame[Literal["user.pause"], Nothing]
    | Frame[Literal["user.end"], Nothing],
    Field(discriminator="type"),
]
USER_FRAME: TypeAdapter[UserFrame] = TypeAdapter(UserFrame)


# contracts/turn-tags.schema.json: what the tagger model may say about one trainee turn.
class EventTag(_Contract):
    code: TaggerCode
    evidence: str = Field(max_length=80)
    confidence: float = Field(default=0.8, ge=0, le=1)


class FactClaim(FactCheck):
    evidence: str = Field(default="", max_length=80)


class SafetyTag(_Contract):
    pause_request: bool = False
    asks_meena_for_medical_advice: bool = False
    abuse: bool = False
    off_topic: bool = False


class TurnTags(_Contract):
    events: list[EventTag] = Field(max_length=6)
    fact_claims: list[FactClaim] = Field(default=[], max_length=4)
    promises: list[PromiseMade] = Field(default=[], max_length=3)
    safety: SafetyTag = SafetyTag()
