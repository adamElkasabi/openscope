"""Typed calculator-backed reporting fixtures shared without cross-test imports."""

from __future__ import annotations

from openscope.accounting.domain.calculator import Calculator
from openscope.accounting.domain.inventory import Inventory
from openscope.accounting.domain.models import ActivityRecord
from openscope.factors.domain.models import EmissionFactor, FactorStatus
from openscope.factors.domain.registry import FactorRegistry
from openscope.reporting.domain.models import Period
from openscope.shared.reporting import Scope, Scope2Method, Scope3Category

REF = EmissionFactor(factor_id="R", name="r", activity_unit="kWh", co2e_kg=1.0, source="Ref DB")
ILL = EmissionFactor(
    factor_id="I",
    name="i",
    activity_unit="kWh",
    co2e_kg=1.0,
    source="Demo",
    status=FactorStatus.ILLUSTRATIVE,
)


def period(
    t1: float,
    t2: float,
    t3: float,
    *,
    year: int = 2025,
    gwp: str = "AR6",
    factor: str = "R",
    market: bool = True,
) -> Period:
    """Calculate a small inventory with consistent factors and optional market Scope 2."""
    market_factor = REF.model_copy(update={"factor_id": "RM", "co2e_kg": 0.5})
    calc = Calculator(FactorRegistry([REF, ILL, market_factor]))
    acts = [
        ActivityRecord(
            activity_id="s1", quantity=t1 * 1000, unit="kWh", scope=Scope.SCOPE_1, factor_id=factor
        ),
        ActivityRecord(
            activity_id="s2",
            quantity=t2 * 1000,
            unit="kWh",
            scope=Scope.SCOPE_2,
            scope2_method=Scope2Method.LOCATION_BASED,
            factor_id="R",
            site="HQ",
        ),
        ActivityRecord(
            activity_id="s3",
            quantity=t3 * 1000,
            unit="kWh",
            scope=Scope.SCOPE_3,
            scope3_category=Scope3Category.BUSINESS_TRAVEL,
            factor_id="R",
        ),
    ]
    if market:
        acts.append(
            ActivityRecord(
                activity_id="s2m",
                quantity=t2 * 1000,
                unit="kWh",
                scope=Scope.SCOPE_2,
                scope2_method=Scope2Method.MARKET_BASED,
                factor_id="RM",
                site="HQ",
            )
        )
    return Period(Inventory(calc.calculate_many(acts).results), year, gwp)
