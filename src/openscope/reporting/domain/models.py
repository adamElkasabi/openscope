"""Mutable disclosure values, shared by report construction and export consumers.

Legacy ``openscope.disclosure`` names remain exact aliases during migration.
Readiness is a projection of supplied checks, not an independent checking policy.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import StrEnum

from openscope.accounting.domain.inventory import Inventory
from openscope.shared.validation import Check, Level


class Framework(StrEnum):
    """Supported climate disclosure framework identifiers."""

    ESRS = "esrs"
    ISSB = "issb"


@dataclass
class Row:
    """One ordered disclosure metric with optional comparative values."""

    key: str
    label: str
    reference: str
    unit: str
    current: float | None
    prior: float | None = None
    base: float | None = None
    indent: int = 0
    note: str = ""
    section: str = "E1-6"

    @property
    def change_vs_prior(self) -> float | None:
        """Return relative change, undefined for absent or zero prior values."""
        if self.current is None or not self.prior:
            return None
        return (self.current - self.prior) / self.prior

    @property
    def change_vs_base(self) -> float | None:
        """Return relative change, undefined for absent or zero base values."""
        if self.current is None or not self.base:
            return None
        return (self.current - self.base) / self.base


@dataclass
class Period:
    """One inventory with its reporting year (current, prior year or base year)."""

    inventory: Inventory
    year: int | None
    gwp_set: str | None = None
    descriptions: dict[str, str] = field(default_factory=dict)


@dataclass
class Disclosure:
    """A mutable disclosure report with supplied checks and basis notes."""

    framework: Framework
    title: str
    reporting_year: int | None
    prior_year: int | None
    base_year: int | None
    rows: list[Row]
    checks: list[Check]
    basis: list[str]
    revenue_currency: str | None

    @property
    def ready(self) -> bool:
        """Return whether the supplied checks contain no blockers."""
        return not any(c.level == Level.BLOCKER for c in self.checks)

    def as_dict(self) -> dict[str, object]:
        """Project the report into its established public serialization shape."""
        rows = []
        for r in self.rows:
            d = asdict(r)
            d["change_vs_prior"] = r.change_vs_prior
            d["change_vs_base"] = r.change_vs_base
            rows.append(d)
        return {
            "framework": self.framework.value,
            "title": self.title,
            "reporting_year": self.reporting_year,
            "prior_year": self.prior_year,
            "base_year": self.base_year,
            "ready": self.ready,
            "rows": rows,
            "checks": [asdict(c) for c in self.checks],
            "basis": self.basis,
            "revenue_currency": self.revenue_currency,
        }
