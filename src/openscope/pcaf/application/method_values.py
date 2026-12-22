"""Adapt already parsed method inputs and explicit FX conversion to domain formulas."""

from __future__ import annotations

from openscope.pcaf.domain.estimation import (
    building_values,
    economic_values,
    physical_values,
    reported_values,
    vehicle_values,
)
from openscope.pcaf.schemas.v2 import (
    Building,
    BuildingEstimate,
    Economic,
    Included,
    Physical,
    Portfolio,
    Reported,
)


def method_values(e: Included, p: Portfolio) -> tuple[float, float, int, bool]:
    """Adapt existing parsed methods and explicit FX conversion to pure formulas."""
    m = e.emissions
    if isinstance(m, Reported):
        return reported_values(m.scope1_tco2e, m.scope2_tco2e, verified=m.verified)
    if isinstance(m, Physical):
        return physical_values(
            m.method,
            m.activities,
            process_scope1=m.process_scope1_tco2e,
            supplier_specific=m.supplier_specific,
        )
    if isinstance(m, Economic):
        i = m.intensity
        if m.method == "economic_revenue":
            assert m.revenue is not None
            amount = p.converted(m.revenue, i.currency)
        else:
            amount = p.converted(e.outstanding, i.currency)
        return economic_values(
            m.method,
            amount,
            asset_turnover=m.asset_turnover,
            scope1_per_unit=i.scope1_tco2e_per_unit,
            scope2_per_unit=i.scope2_tco2e_per_unit,
        )
    if isinstance(m, BuildingEstimate):
        assert isinstance(e.asset, Building)
        return building_values(
            m.method,
            m.annual_energy,
            floor_area_m2=e.asset.floor_area_m2,
            scope1_kg_per_kwh=m.factor_scope1_kgco2e_per_kwh,
            scope2_kg_per_kwh=m.factor_scope2_kgco2e_per_kwh,
        )
    return vehicle_values(
        m.annual_distance_km,
        distance_basis=m.distance_basis,
        efficiency_basis=m.efficiency_basis,
        fuel_litres_per_100km=m.fuel_litres_per_100km,
        electricity_kwh_per_100km=m.electricity_kwh_per_100km,
        fuel_factor_kgco2e_per_litre=m.fuel_factor_kgco2e_per_litre,
        electricity_factor_kgco2e_per_kwh=m.electricity_factor_kgco2e_per_kwh,
    )
