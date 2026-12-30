"""The clocks of a call in progress."""

from collections.abc import Mapping

from app.core.scenario import Scenario
from app.core.session import CallSession

DEFAULT_SCENARIO = "S1"
WORDS_PER_SECOND = 2.5  # roughly how fast the voice speaks; Twilio does not report playback


def scenario_or_default(scenarios: Mapping[str, Scenario], scenario_id: str | None) -> Scenario:
    return scenarios.get(scenario_id or "", scenarios[DEFAULT_SCENARIO])


class LiveCall:
    """A session plus its clocks. They belong to the call, not to one connection."""

    def __init__(self, session: CallSession, *, now: float, max_seconds: float) -> None:
        self.session = session
        self.deadline = now + max_seconds
        self.speaking_until = now
        self.quiet_from = now  # silence is counted from here
        self.announced_listening = False

    def spoke(self, text: str, now: float) -> None:
        length = len(text.split()) / WORDS_PER_SECOND
        self.speaking_until = max(now, self.speaking_until) + length
        self.announced_listening = False

    def caller_active(self, now: float) -> None:
        self.quiet_from = now
