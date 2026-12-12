"""Compatibility rule API; deterministic matching lives in classify.domain.rules.

The temporary subclass only retains CSV/resource construction and the historical
loading-capable addition result. Rule is an exact alias, not a duplicate policy.
"""

from __future__ import annotations

from pathlib import Path

from openscope.classify.domain.rules import Rule as Rule
from openscope.classify.domain.rules import RuleSet as _RuleSet

__all__ = ["Rule", "RuleSet"]


class RuleSet(_RuleSet):
    """Historical loading-capable rule set, inheriting all matching policy."""

    def __add__(self, other: _RuleSet) -> RuleSet:
        """Keep concatenation loading-capable while delegating its ordered policy."""
        return RuleSet(super().__add__(other).rules)

    @classmethod
    def from_csv(cls, path: str | Path) -> RuleSet:
        """Load CSV rules through the explicit file adapter, retaining the class."""
        from openscope.infrastructure.files.classification_rules import load_rule_csv

        return cls(load_rule_csv(path).rules)

    @classmethod
    def default(cls) -> RuleSet:
        """Load the original bundled exclusion rules through the dataset adapter."""
        from openscope.infrastructure.datasets.classification_rules import load_default_rules

        return cls(load_default_rules().rules)

    @classmethod
    def _parse(cls, lines: list[str], origin: str) -> RuleSet:
        from openscope.infrastructure.files.classification_rules import read_rule_rows

        return cls(read_rule_rows(lines, origin))
