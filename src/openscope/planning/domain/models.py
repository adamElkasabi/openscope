"""Planning scenario inputs and mutable result values, without transport dependencies.

These working models retain existing validation and mutability. They are not
immutable approved targets or validated science-based commitments.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator

from openscope.accounting.domain.models import EmissionResult

__all__ = [
    "SBTI_NEAR_TERM_RATES",
    "LeverSelector",
    "Lever",
    "Scenario",
    "LeverResult",
    "GroupResult",
    "PathwayResult",
]

SBTI_NEAR_TERM_RATES = {"scope12": 0.042, "scope3": 0.025}


def _original_schema_description(schema: dict[str, JsonValue]) -> None:
    # These two original API schemas had no description. Keep the wire contract
    # unchanged while documenting their Python classes for library consumers.
    schema.pop("description", None)


class LeverSelector(BaseModel):
    """Which inventory lines a lever acts on (all given conditions must match)."""

    scopes: list[int] | None = None
    scope3_categories: list[int] | None = None
    text: str | None = Field(
        default=None, description="Case-insensitive match on activity id, description or factor"
    )
    activity_ids: list[str] | None = None

    def matches(self, r: EmissionResult, description: str) -> bool:
        """Match all supplied scope, category, ID and text conditions.

        Args:
            r: Explicit inventory result to test.
            description: Activity description used alongside its ID and factor.

        Returns:
            Whether every nonempty selector condition matches.
        """
        if self.scopes and int(r.scope) not in self.scopes:
            return False
        if self.scope3_categories and (
            r.scope3_category is None or int(r.scope3_category) not in self.scope3_categories
        ):
            return False
        if self.activity_ids and r.activity_id not in self.activity_ids:
            return False
        if self.text:
            hay = f"{r.activity_id} {description} {r.factor_id}".lower()
            if not all(t in hay for t in self.text.lower().split()):
                return False
        return True


class Lever(BaseModel):
    """An abatement assumption with existing reduction bounds, timing and costs."""

    model_config = ConfigDict(json_schema_extra=_original_schema_description)

    id: str
    name: str
    selector: LeverSelector
    reduction: float = Field(ge=0, le=1, description="Share of matched emissions removed")
    reduction_low: float | None = Field(default=None, ge=0, le=1)
    reduction_high: float | None = Field(default=None, ge=0, le=1)
    start_year: int
    ramp_years: int = Field(default=1, ge=1)
    capex: float = Field(default=0, ge=0)
    annual_opex_change: float = 0.0  # negative = savings
    lifetime_years: int = Field(default=10, ge=1)
    assumptions: str = ""

    @model_validator(mode="after")
    def _bounds(self) -> Lever:
        lo = self.reduction if self.reduction_low is None else self.reduction_low
        hi = self.reduction if self.reduction_high is None else self.reduction_high
        if not lo <= self.reduction <= hi:
            raise ValueError(f"lever {self.id}: need reduction_low <= reduction <= reduction_high")
        return self

    @property
    def low(self) -> float:
        """Return the lower reduction bound, defaulting to the mode."""
        return self.reduction if self.reduction_low is None else self.reduction_low

    @property
    def high(self) -> float:
        """Return the upper reduction bound, defaulting to the mode."""
        return self.reduction if self.reduction_high is None else self.reduction_high

    def ramp(self, year: int) -> float:
        """Return the clipped implementation fraction for a year.

        Args:
            year: Year to evaluate, with the first increment in start_year.

        Returns:
            Implementation fraction between zero and one inclusive.
        """
        return min(max((year - self.start_year + 1) / self.ramp_years, 0.0), 1.0)


class Scenario(BaseModel):
    """Seeded pathway inputs, linear targets and existing horizon/ID validation."""

    model_config = ConfigDict(json_schema_extra=_original_schema_description)

    name: str = "Scenario"
    currency: str = "USD"
    base_year: int
    target_year: int
    bau_growth: dict[str, float] = Field(
        default_factory=lambda: {"1": 0.0, "2": 0.0, "3": 0.0},
        description="Annual BAU growth per scope, keys '1', '2', '3'",
    )
    bau_growth_uncertainty: float = Field(default=0.01, ge=0)
    target_rate_scope12: float = Field(default=SBTI_NEAR_TERM_RATES["scope12"], ge=0, le=1)
    target_rate_scope3: float = Field(default=SBTI_NEAR_TERM_RATES["scope3"], ge=0, le=1)
    discount_rate: float = Field(default=0.08, ge=0, le=1)
    levers: list[Lever] = Field(default_factory=list)
    simulations: int = Field(default=1000, ge=10, le=20000)
    seed: int = 42

    @model_validator(mode="after")
    def _years(self) -> Scenario:
        if self.target_year <= self.base_year:
            raise ValueError("target_year must be after base_year")
        if self.target_year - self.base_year > 60:
            raise ValueError("horizon is limited to 60 years")
        ids = [lv.id for lv in self.levers]
        if len(ids) != len(set(ids)):
            raise ValueError("lever ids must be unique")
        return self


@dataclass
class LeverResult:
    """Interaction-adjusted abatement and cost for one merit-ordered lever."""

    id: str
    name: str
    matched_lines: int
    addressed_tco2e: float  # base-year emissions of the matched lines
    abatement_tco2e: float  # interaction-adjusted, full implementation, base-year activity
    annualised_cost: float
    mac: float | None  # currency per tCO2e
    merit_rank: int
    abatement_by_target_year_tco2e: float  # in the target year, deterministic pathway
    abatement_by_target_year_scope12_tco2e: float = 0.0
    abatement_by_target_year_scope3_tco2e: float = 0.0


@dataclass
class GroupResult:
    """Target-year outcome for one target boundary (Scope 1+2 or Scope 3)."""

    base_tco2e: float
    target_tco2e: float
    pathway_tco2e: float
    gap_tco2e: float  # positive = shortfall
    probability_meets_target: float


@dataclass
class PathwayResult:
    """Deterministic and seeded uncertainty trajectories for both target boundaries."""

    years: list[int]
    bau: list[float]
    pathway: list[float]  # deterministic (mode values)
    p10: list[float]
    p50: list[float]
    p90: list[float]
    target: list[float]
    levers: list[LeverResult]
    base_tco2e: float
    target_year_tco2e: float
    target_year_gap_tco2e: float  # deterministic pathway minus target (positive = shortfall)
    probability_meets_target: float
    scope12: GroupResult
    scope3: GroupResult
    currency: str
    # deterministic pathway and target per boundary, by year
    pathway_scope12: list[float] = field(default_factory=list)
    pathway_scope3: list[float] = field(default_factory=list)
    target_scope12: list[float] = field(default_factory=list)
    target_scope3: list[float] = field(default_factory=list)
