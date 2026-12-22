"""Existing PCAF emissions formulas and evidence-derived scores, without parsing or FX.

Inputs are already validated by the unchanged versioned schemas. Monetary values
are explicitly converted by the caller; no factor lookup or evidence inference occurs.
"""

from collections.abc import Sequence
from typing import Protocol


class ActivityInputs(Protocol):
    """Read-only physical activity fields consumed without copying schema objects."""

    @property
    def scope(self) -> int:
        """Declared Scope 1 or Scope 2 boundary."""
        ...

    @property
    def quantity(self) -> float:
        """Measured quantity in the declared factor unit."""
        ...

    @property
    def factor_kgco2e_per_unit(self) -> float:
        """Explicit supplied factor in kilograms per matching unit."""
        ...


def reported_values(
    scope1: float, scope2: float, *, verified: bool
) -> tuple[float, float, int, bool]:
    """Return original reported emissions and assurance-derived score, not assurance."""
    return scope1, scope2, 1 if verified else 2, False


def physical_values(
    method: str,
    activities: Sequence[ActivityInputs],
    *,
    process_scope1: float,
    supplier_specific: bool,
) -> tuple[float, float, int, bool]:
    """Sum existing physical activities by scope, preserving order and kg/t conversion."""
    values = {
        s: sum(a.quantity * a.factor_kgco2e_per_unit / 1000 for a in activities if a.scope == s)
        for s in (1, 2)
    }
    score = {
        "physical_energy": 2,
        "physical_production": 3,
        "vehicle_fuel": 1,
        "building_energy": 1 if supplier_specific else 2,
    }[method]
    return values[1] + process_scope1, values[2], score, False


def economic_values(
    method: str,
    converted_amount: float,
    *,
    asset_turnover: float | None,
    scope1_per_unit: float,
    scope2_per_unit: float,
) -> tuple[float, float, int, bool]:
    """Estimate from converted revenue or balance, preserving direct-proxy semantics."""
    amount = (
        converted_amount
        if method == "economic_revenue"
        else converted_amount * (asset_turnover or 1)
    )
    return (
        amount * scope1_per_unit,
        amount * scope2_per_unit,
        4 if method == "economic_revenue" else 5,
        method != "economic_revenue",
    )


def building_values(
    method: str,
    annual_energy: float,
    *,
    floor_area_m2: float | None,
    scope1_kg_per_kwh: float,
    scope2_kg_per_kwh: float,
) -> tuple[float, float, int, bool]:
    """Apply existing area or per-building statistics and their original quality scores."""
    energy = annual_energy * (1 if method == "building_average" else (floor_area_m2 or 0))
    return (
        energy * scope1_kg_per_kwh / 1000,
        energy * scope2_kg_per_kwh / 1000,
        {"building_energy_label": 3, "building_statistical_area": 4, "building_average": 5}[method],
        False,
    )


def vehicle_values(
    annual_distance_km: float,
    *,
    distance_basis: str,
    efficiency_basis: str,
    fuel_litres_per_100km: float,
    electricity_kwh_per_100km: float,
    fuel_factor_kgco2e_per_litre: float,
    electricity_factor_kgco2e_per_kwh: float,
) -> tuple[float, float, int, bool]:
    """Keep fuel/electricity arithmetic separate and retain all five vehicle scores."""
    distance = annual_distance_km / 100
    score = (
        (1 if distance_basis == "actual" else 2 if distance_basis == "local_statistics" else 3)
        if efficiency_basis == "make_model"
        else (4 if efficiency_basis == "vehicle_type" else 5)
    )
    return (
        distance * fuel_litres_per_100km * fuel_factor_kgco2e_per_litre / 1000,
        distance * electricity_kwh_per_100km * electricity_factor_kgco2e_per_kwh / 1000,
        score,
        False,
    )


def scope3_values(
    method: str,
    *,
    tco2e: float | None,
    verified: bool,
    converted_revenue: float | None,
    tco2e_per_currency: float | None,
) -> tuple[float, int]:
    """Return existing reported or revenue-estimated Scope 3 and its separate score."""
    if method == "reported":
        return tco2e or 0, 1 if verified else 2
    assert converted_revenue is not None
    return converted_revenue * (tco2e_per_currency or 0), 4
