from openscope import (
    ActivityRecord,
    Calculator,
    EmissionFactor,
    FactorRegistry,
    Inventory,
    Scope,
    Scope2Method,
)


def _mixed_inventory() -> Inventory:
    grid = EmissionFactor(
        factor_id="G",
        name="grid",
        activity_unit="kWh",
        co2e_kg=0.2,
        source="t",
        energy_kwh_per_unit=1,
        energy_source="electricity",
        biogenic_co2_kg=0.1,
        scope2_method=Scope2Method.LOCATION_BASED,
    )
    rego = EmissionFactor(
        factor_id="R",
        name="rego",
        activity_unit="kWh",
        co2e_kg=0.0,
        source="t",
        energy_kwh_per_unit=1,
        energy_source="renewable_electricity",
        scope2_method=Scope2Method.MARKET_BASED,
    )
    gas = EmissionFactor(
        factor_id="F",
        name="gas",
        activity_unit="kWh",
        co2e_kg=0.18,
        source="t",
        energy_kwh_per_unit=1,
        energy_source="fossil_fuel",
    )
    calc = Calculator(FactorRegistry([grid, rego, gas]))
    a = [
        ActivityRecord(activity_id="hq-lb", quantity=1000_000, unit="kWh", scope=Scope.SCOPE_2,
                       site="HQ", factor_id="G"),
        # certificates for more than the site uses: capped at consumption
        ActivityRecord(activity_id="hq-mb", quantity=1200_000, unit="kWh", scope=Scope.SCOPE_2,
                       site="HQ", factor_id="R"),
        ActivityRecord(activity_id="wh-lb", quantity=500_000, unit="kWh", scope=Scope.SCOPE_2,
                       site="WH", factor_id="G"),
        ActivityRecord(activity_id="boiler", quantity=2000_000, unit="kWh", scope=Scope.SCOPE_1,
                       factor_id="F"),
    ]  # fmt: skip
    return Inventory(calc.calculate_many(a).results)
