from __future__ import annotations

from openscope import ActivityRecord, Calculator, EmissionFactor, FactorRegistry, Inventory, Scope


def inventory(mode: str = "complete", same_site: bool = False) -> Inventory:
    factors = [
        EmissionFactor(
            factor_id="known",
            name="known electricity",
            activity_unit="kWh",
            co2e_kg=0.2,
            source="test measured factor",
            energy_kwh_per_unit=1,
            energy_source="electricity",
            fossil_share=0.6,
            nuclear_share=0.1,
            renewable_share=0.3,
        ),
        EmissionFactor(
            factor_id="unknown",
            name="unclassified electricity",
            activity_unit="kWh",
            co2e_kg=0.2,
            source="test measured factor",
            energy_kwh_per_unit=1,
            energy_source="electricity",
        ),
        EmissionFactor(
            factor_id="fuel",
            name="fuel",
            activity_unit="kWh",
            co2e_kg=0.1,
            source="test measured factor",
            energy_kwh_per_unit=1,
            energy_source="fossil_fuel",
        ),
        EmissionFactor(
            factor_id="heat",
            name="heat",
            activity_unit="kWh",
            co2e_kg=0.1,
            source="test measured factor",
            energy_kwh_per_unit=1,
            energy_source="heat",
        ),
    ]
    activities = [
        ActivityRecord(
            activity_id="one",
            quantity=500_000,
            unit="kWh",
            scope=Scope.SCOPE_2,
            factor_id="unknown" if mode == "unknown" else "known",
            site="one",
        ),
        ActivityRecord(
            activity_id="two",
            quantity=500_000,
            unit="kWh",
            scope=Scope.SCOPE_2,
            factor_id="unknown" if mode in {"unknown", "partial"} else "known",
            site="one" if same_site else "two",
        ),
        ActivityRecord(
            activity_id="fuel",
            quantity=2_000_000,
            unit="kWh",
            scope=Scope.SCOPE_1,
            factor_id="fuel",
        ),
    ]
    if mode == "heat":
        activities.append(
            ActivityRecord(
                activity_id="heat",
                quantity=100_000,
                unit="kWh",
                scope=Scope.SCOPE_2,
                factor_id="heat",
                site="heat",
            )
        )
    results = Calculator(FactorRegistry(factors)).calculate_many(activities).results
    if mode == "missing":
        results = [
            r.model_copy(update={"energy_kwh": None}) if r.activity_id == "fuel" else r
            for r in results
        ]
    return Inventory(results)
