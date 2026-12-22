"""Mutable target report values; no serialization adapters or disclosure dependency."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from openscope.shared.validation import Check

__all__ = ["Milestone", "Target", "LeverContribution", "TargetDisclosure"]


@dataclass
class Milestone:
    """One target-year value, base-relative reduction and deterministic gap."""

    year: int
    target_tco2e: float
    reduction_vs_base: float  # fraction
    expected_tco2e: float  # deterministic pathway with the planned levers
    gap_tco2e: float  # expected minus target; positive = shortfall


@dataclass
class Target:
    """One existing absolute target boundary and its supporting trajectory values."""

    key: str  # "scope12" or "scope3"
    boundary: str
    scopes: list[int]
    base_year: int
    base_tco2e: float
    scope_shares: dict[str, float]  # share of each scope in the base value (combined targets)
    annual_rate: float  # linear, fraction of base-year emissions a year
    target_year: int
    milestones: list[Milestone]
    probability_meets_target: float  # in the target year, Monte Carlo
    bau_tco2e: float  # business-as-usual emissions in the target year (no levers)
    required_reduction_tco2e: float  # BAU minus target, in the target year
    planned_reduction_tco2e: float  # sum of lever contributions in the target year
    ambition: str  # how the rate compares with the SBTi near-term minimum


@dataclass
class LeverContribution:
    """A lever contribution allocated to the existing two target boundaries."""

    id: str
    name: str
    scope12_tco2e: float  # abatement in the target year, deterministic pathway
    scope3_tco2e: float
    share_of_scope12_reduction: float | None  # of the planned Scope 1+2 reduction
    share_of_scope3_reduction: float | None
    assumptions: str


@dataclass
class TargetDisclosure:
    """Editable target report and readiness values, not an assured filing."""

    title: str
    scenario: str
    reporting_year: int | None
    base_year: int
    target_year: int
    scope2_basis: str
    gases: list[str]
    targets: list[Target]
    levers: list[LeverContribution]
    checks: list[Check]
    basis: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, object]:
        """Return the existing report mapping with severity values as strings.

        Returns:
            Detached nested dataclass values with the original JSON-ready shape.
        """
        out = asdict(self)
        out["checks"] = [{**asdict(c), "level": c.level.value} for c in self.checks]
        return out
