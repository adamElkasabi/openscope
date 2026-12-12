"""Deterministic in-memory classification rules, without CSV or resource loading."""

from __future__ import annotations

import re
from dataclasses import dataclass

from openscope.classify.domain.models import Classification, Decision, LedgerLine, Source
from openscope.shared.reporting import Scope3Category

__all__ = ["Rule", "RuleSet"]


@dataclass(frozen=True)
class Rule:
    """Frozen matching rule; returns a fresh mutable classification on request."""

    rule_id: str
    field: str
    pattern: re.Pattern[str]
    decision: Decision
    scope3_category: Scope3Category | None = None
    factor_id: str | None = None
    note: str = ""

    def matches(self, line: LedgerLine) -> bool:
        """Match the configured field, or joined supported fields, using its regex."""
        if self.field == "any":
            text = " ".join((line.description, line.supplier, line.account, line.account_name))
        else:
            text = str(getattr(line, self.field))
        return bool(self.pattern.search(text))

    def classification(self) -> Classification:
        """Return the existing confidence-one rule decision and rationale."""
        return Classification(
            decision=self.decision,
            scope3_category=self.scope3_category,
            factor_id=self.factor_id,
            confidence=1.0,
            source=Source.RULE,
            rationale=f"rule {self.rule_id}: {self.note}".rstrip(": "),
        )


class RuleSet:
    """Ordered direct rule policy; the first matching rule wins."""

    def __init__(self, rules: list[Rule] | None = None) -> None:
        """Copy the input list, retaining its ordered rule references."""
        self.rules = list(rules or [])

    def __len__(self) -> int:
        """Return the recorded rule count."""
        return len(self.rules)

    def __add__(self, other: RuleSet) -> RuleSet:
        """Return a fresh set with left rules first, without changing either input."""
        return RuleSet(self.rules + other.rules)

    def match(self, line: LedgerLine) -> Rule | None:
        """Return the first matching original rule, or None."""
        return next((r for r in self.rules if r.matches(line)), None)
