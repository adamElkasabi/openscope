"""Factor values, provenance categories and existing validation policy.

EmissionFactor preserves its historical Pydantic field-frozen contract. Its nested
``gases`` dictionary is not deeply immutable: do not treat it as an immutable audit
snapshot. A later snapshot contract must explicitly copy/freeze nested collections.
No filesystem, registry loading or framework transport belongs in this module.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from openscope.shared.reporting import EnergySource, Scope, Scope2Method, Scope3Category

__all__ = ["FactorStatus", "EmissionFactor"]


class FactorStatus(StrEnum):
    """Provenance category of a reference, illustrative or user-supplied factor."""

    REFERENCE = "reference"  # transcribed from a published source, cite & verify version
    ILLUSTRATIVE = "illustrative"  # placeholder for demos/tests — never for real reporting
    CUSTOM = "custom"


class EmissionFactor(BaseModel):
    """An emission factor expressed per one ``activity_unit``.

    Either per-gas values (``gases``, in kg of gas per unit) or a pre-aggregated
    ``co2e_kg`` may be given. Per-gas factors are preferred because they allow
    re-calculation under a different GWP set.
    """

    model_config = ConfigDict(frozen=True, allow_inf_nan=False)

    factor_id: str
    name: str
    activity_unit: str
    gases: dict[str, float] = Field(default_factory=dict)
    co2e_kg: float | None = None
    gwp_basis: str | None = None  # GWP set behind a pre-aggregated co2e_kg, e.g. "AR5"
    scope: Scope | None = None
    scope3_category: Scope3Category | None = None
    scope2_method: Scope2Method | None = None
    region: str = "GLOBAL"
    year: int | None = None
    source: str
    source_url: str | None = None
    status: FactorStatus = FactorStatus.REFERENCE
    notes: str | None = None
    # energy content per activity unit (kWh, net calorific value) and its source, for E1-5
    energy_kwh_per_unit: float | None = Field(default=None, ge=0)
    energy_source: EnergySource | None = None
    # biogenic CO2 per activity unit (kg), reported outside the scopes
    biogenic_co2_kg: float | None = Field(default=None, ge=0)
    # for electricity factors: the generation mix behind the factor (shares summing to 1), e.g.
    # a national residual mix. Used to split purchased electricity in ESRS E1-5.
    fossil_share: float | None = Field(default=None, ge=0, le=1)
    nuclear_share: float | None = Field(default=None, ge=0, le=1)
    renewable_share: float | None = Field(default=None, ge=0, le=1)
    # upstream factors for Scope 3 Category 3 (fuel- and energy-related activities), applied to
    # the same activity quantity: well-to-tank, transmission and distribution losses
    cat3_factor_ids: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _has_values(self) -> EmissionFactor:
        if not self.gases and self.co2e_kg is None:
            raise ValueError(f"Factor {self.factor_id} needs per-gas values or co2e_kg")
        if any(v < 0 for v in self.gases.values()) or (self.co2e_kg or 0) < 0:
            raise ValueError(f"Factor {self.factor_id} has negative values")
        shares = (self.fossil_share, self.nuclear_share, self.renewable_share)
        if any(v is not None for v in shares):
            if any(v is None for v in shares):
                raise ValueError(
                    f"Factor {self.factor_id}: give all of fossil, nuclear and renewable shares"
                )
            if abs(sum(v for v in shares if v is not None) - 1) > 0.005:
                raise ValueError(f"Factor {self.factor_id}: generation mix shares must sum to 1")
        return self

    @property
    def supply_mix(self) -> tuple[float, float, float] | None:
        """(fossil, nuclear, renewable) shares of the generation behind the factor, if known."""
        if self.fossil_share is None or self.nuclear_share is None or self.renewable_share is None:
            return None
        return (self.fossil_share, self.nuclear_share, self.renewable_share)
