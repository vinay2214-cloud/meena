"""Loads content/rubric.yaml, the numbers behind trust and stance. Read once at startup."""

from pathlib import Path
from typing import Self, get_args

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.contracts_models import Stance, TaggerCode

RUBRIC_PATH = Path(__file__).resolve().parents[3] / "content" / "rubric.yaml"


class _Table(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore", allow_inf_nan=False)


class TrustRules(_Table):
    min: float
    max: float
    per_turn_cap: float = Field(gt=0)
    repeat_window_turns: int = Field(ge=0)
    repeat_multiplier: float = Field(ge=0, le=1)
    fact_contradiction_delta: float = Field(le=0)


class Rubric(_Table):
    trust: TrustRules
    deltas: dict[TaggerCode, float]
    stance_thresholds: dict[Stance, float]  # inclusive lower bounds

    @model_validator(mode="after")
    def _complete(self) -> Self:
        if set(self.deltas) != set(get_args(TaggerCode)):
            raise ValueError("deltas must list every tagger code exactly once")
        bounds = [self.stance_thresholds.get(stance) for stance in get_args(Stance)]
        numbers = [bound for bound in bounds if bound is not None]
        if len(numbers) != len(bounds) or numbers != sorted(set(numbers)):
            raise ValueError("stance_thresholds must rise from closing to ready")
        if numbers[0] != self.trust.min:
            raise ValueError("the closing stance must start at the lowest trust")
        return self

    def stance(self, trust: float) -> Stance:
        reached: list[Stance] = [s for s in get_args(Stance) if trust >= self.stance_thresholds[s]]
        return reached[-1]

    def clamp(self, trust: float) -> float:
        return max(self.trust.min, min(self.trust.max, trust))


def load_rubric(path: Path = RUBRIC_PATH) -> Rubric:
    return Rubric.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
