from __future__ import annotations

from openscope import ActivityRecord, Calculator, EmissionFactor, FactorRegistry, Inventory, Scope
from openscope.shared.reporting import Scope2Method


def heat_inventory(rows: list[tuple[str | None, str, Scope2Method, float]]) -> Inventory:
    factors = [
        EmissionFactor(
            factor_id=key,
            name=key,
            activity_unit="kWh",
            co2e_kg=0.2,
            source="Synthetic regression fixture",
            energy_kwh_per_unit=1,
            energy_source=source,
        )
        for key, source in (("heat", "heat"), ("electricity", "electricity"))
    ]
    activities = [
        ActivityRecord(
            activity_id=str(i),
            quantity=mwh * 1000,
            unit="kWh",
            scope=Scope.SCOPE_2,
            scope2_method=method,
            factor_id=source,
            site=site,
        )
        for i, (site, source, method, mwh) in enumerate(rows)
    ]
    return Inventory(Calculator(FactorRegistry(factors)).calculate_many(activities).results)
