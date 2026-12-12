"""Activity and calculation-result records with existing validation contracts.

These records intentionally retain their editable builder/working-result behavior.
They are not immutable persisted calculation or evidence snapshots. Structural
migration does not change validation, numerical policy or historical JSON shapes.
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, Field, model_validator

from openscope.factors.domain.models import FactorStatus
from openscope.shared.reporting import (
    CalculationMethod,
    EnergySource,
    Scope,
    Scope2Method,
    Scope3Category,
)

__all__ = ["ActivityRecord", "EmissionResult"]


class ActivityRecord(BaseModel):
    """One line of activity data: a fuel bill, a meter reading, or a ledger line."""

    model_config = ConfigDict(allow_inf_nan=False)

    activity_id: str
    description: str = ""
    quantity: float = Field(ge=0)
    unit: str
    scope: Scope
    scope3_category: Scope3Category | None = None
    scope2_method: Scope2Method | None = None
    factor_id: str | None = None
    method: CalculationMethod = CalculationMethod.AVERAGE_DATA
    period_start: date | None = None
    period_end: date | None = None
    price_year: int | None = None  # year the spend was incurred; defaults to the period's year
    site: str | None = None
    supplier: str | None = None

    @model_validator(mode="after")
    def _category_consistency(self) -> ActivityRecord:
        if self.scope == Scope.SCOPE_3 and self.scope3_category is None:
            raise ValueError(f"Activity {self.activity_id}: Scope 3 requires a scope3_category")
        if self.scope != Scope.SCOPE_3 and self.scope3_category is not None:
            raise ValueError(f"Activity {self.activity_id}: scope3_category only valid for Scope 3")
        if self.scope2_method is not None and self.scope != Scope.SCOPE_2:
            raise ValueError(f"Activity {self.activity_id}: scope2_method only valid for Scope 2")
        if self.period_start and self.period_end and self.period_end < self.period_start:
            raise ValueError(f"Activity {self.activity_id}: period_end before period_start")
        return self

    @property
    def spend_year(self) -> int | None:
        """Return the explicit price year or the end/start period year, if known."""
        if self.price_year is not None:
            return self.price_year
        d = self.period_end or self.period_start
        return d.year if d else None


class EmissionResult(BaseModel):
    """The outcome of applying one factor to one activity, with a full audit trail."""

    model_config = ConfigDict(allow_inf_nan=False)

    activity_id: str
    scope: Scope
    scope3_category: Scope3Category | None
    scope2_method: Scope2Method | None
    method: CalculationMethod
    site: str | None = None
    factor_id: str
    factor_source: str
    factor_status: FactorStatus
    gwp_set: str
    quantity: float
    unit: str
    converted_quantity: float
    factor_unit: str
    gas_kg: dict[str, float]
    co2e_kg: float
    data_quality_score: int = Field(ge=1, le=5)
    trace: list[str]
    energy_kwh: float | None = None
    energy_source: EnergySource | None = None
    biogenic_co2_kg: float | None = None
    # (fossil, nuclear, renewable) generation mix of the electricity factor, if published
    supply_mix: tuple[float, float, float] | None = None
    # for a Category 3 line derived automatically: the Scope 1/2 activity it comes from
    derived_from: str | None = None

    @property
    def co2e_t(self) -> float:
        """Return this result's kilograms of CO2e expressed in metric tonnes."""
        return self.co2e_kg / 1000
