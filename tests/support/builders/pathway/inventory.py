from openscope import (
    ActivityRecord,
    Calculator,
    FactorRegistry,
    Inventory,
    Scope,
    Scope3Category,
)
from tests.support.builders.pathway.constants import F


def inventory(**lines: tuple[int, float]) -> tuple[Inventory, dict[str, str]]:
    """lines: activity_id -> (scope, tCO2e)."""
    calc = Calculator(FactorRegistry([F]))
    acts = []
    for aid, (scope, t) in lines.items():
        kw: dict[str, object] = {}
        if scope == 3:
            kw["scope3_category"] = Scope3Category.BUSINESS_TRAVEL
        acts.append(
            ActivityRecord(
                activity_id=aid,
                description=aid,
                quantity=t * 1000,
                unit="kWh",
                scope=Scope(scope),
                factor_id="F",
                **kw,
            )  # fmt: skip
        )
    return Inventory(calc.calculate_many(acts).results), {
        a.activity_id: a.description for a in acts
    }
