"""Checks the tagger's fact claims against content/fact_sheet.yaml.

The sheet is DRAFT_UNREVIEWED: a claim says whether the trainee agreed with the sheet,
never that a statement is medically true.
"""

from collections.abc import Iterable, Mapping
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field

from app.contracts_models import FactClaim

FACT_SHEET_PATH = Path(__file__).resolve().parents[3] / "content" / "fact_sheet.yaml"


class _Fact(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")

    id: str = Field(pattern=r"^F[0-9]{2}$")
    statement: str = Field(min_length=1)


def load_facts(path: Path = FACT_SHEET_PATH) -> dict[str, str]:
    """Statement by fact id. Read once at startup, so a broken sheet stops the boot."""
    facts = [
        _Fact.model_validate(fact) for fact in yaml.safe_load(path.read_text("utf-8"))["facts"]
    ]
    by_id = {fact.id: fact.statement for fact in facts}
    if not facts or len(by_id) != len(facts):
        raise ValueError("fact sheet needs at least one fact and unique ids")
    return by_id


def known_claims(claims: Iterable[FactClaim], facts: Mapping[str, str]) -> list[FactClaim]:
    """Claims about facts in the sheet, one per fact. "contradicts" wins over the others,
    so a turn that says both things still makes Meena doubt."""
    kept: dict[str, FactClaim] = {}
    for claim in claims:
        if claim.fact_id not in facts:
            continue
        if claim.fact_id not in kept or claim.stance == "contradicts":
            kept[claim.fact_id] = claim
    return list(kept.values())
