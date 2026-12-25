"""Spend check used by every route that starts a call (order: kill switch, budget, per-IP).

S11 replaces NoBudget with the monthly budget in docs/02 section 7.
"""

from typing import Protocol


class Budget(Protocol):
    def exhausted(self) -> bool: ...


class NoBudget:
    """Not enforced yet: never exhausted."""

    def exhausted(self) -> bool:
        return False
