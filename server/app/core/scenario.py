"""Loads content/scenarios/*.yaml: who Meena is, what worries her, and the rules code applies.

Scenario text is DRAFT_UNREVIEWED until a clinician signs it; `status` is kept so the UI can say so.
"""

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field

from app.core.state_engine import ScenarioRules

SCENARIOS_PATH = Path(__file__).resolve().parents[3] / "content" / "scenarios"


class _Strict(BaseModel):
    # An unknown key stops the boot: a misspelt pressure_limit must not be ignored.
    model_config = ConfigDict(frozen=True, extra="forbid")


class Character(_Strict):
    name: str
    age_range: str
    child: str
    setting: str
    traits: tuple[str, ...] = ()


class Scenario(_Strict):
    id: str = Field(pattern=r"^S[0-9]+$")
    name: str
    status: str
    persona: Character
    trust_start: float = Field(ge=0, le=100)
    opening_line: str = Field(min_length=1)
    primary_concern: str = Field(min_length=1)
    secondary_concern: str = Field(min_length=1)
    constraints: tuple[str, ...] = ()
    rumour_voiced_as_heard: str | None = None
    rules: tuple[str, ...] = ()
    pressure_limit: int | None = Field(default=None, ge=1)
    can_agree: bool = True

    def engine_rules(self) -> ScenarioRules:
        return ScenarioRules(
            trust_start=self.trust_start,
            concerns=(self.primary_concern, self.secondary_concern),
            can_agree=self.can_agree,
            pressure_limit=self.pressure_limit,
        )


def load_scenarios(path: Path = SCENARIOS_PATH) -> dict[str, Scenario]:
    """Every scenario by id. Read once at startup, so a broken file stops the boot."""
    # macOS writes "._*" files on exFAT drives.
    files = [file for file in sorted(path.glob("*.yaml")) if not file.name.startswith(".")]
    scenarios = [Scenario.model_validate(yaml.safe_load(file.read_text("utf-8"))) for file in files]
    by_id = {scenario.id: scenario for scenario in scenarios}
    if not scenarios or len(by_id) != len(scenarios):
        raise ValueError("need at least one scenario, each with its own id")
    return by_id
