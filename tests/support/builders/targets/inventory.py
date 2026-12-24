from __future__ import annotations

from openscope.accounting.domain.inventory import Inventory
from openscope.accounting.domain.models import ActivityRecord
from openscope.factors import FactorRegistry
from openscope.factors.domain.models import EmissionFactor
from openscope.interfaces.library.calculator import Calculator
from openscope.shared.reporting import Scope


def _inventory() -> Inventory:
    reg = FactorRegistry([
        EmissionFactor(factor_id="GAS", name="gas", activity_unit="kWh", gases={"CO2": 0.2},
                       source="t"),
        EmissionFactor(factor_id="EL", name="grid", activity_unit="kWh", co2e_kg=0.1, source="t"),
        EmissionFactor(factor_id="AIR", name="flights", activity_unit="pkm", co2e_kg=0.2,
                       source="t"),
    ])  # fmt: skip
    acts = [
        ActivityRecord(activity_id="gas", description="boiler gas", quantity=300_000,
                       unit="kWh", scope=Scope.SCOPE_1, factor_id="GAS"),
        ActivityRecord(activity_id="el", description="office", quantity=400_000, unit="kWh",
                       scope=Scope.SCOPE_2, factor_id="EL"),
        ActivityRecord(activity_id="air", description="flights", quantity=500_000, unit="pkm",
                       scope=Scope.SCOPE_3, scope3_category=6, factor_id="AIR"),
    ]  # fmt: skip
    return Inventory(Calculator(reg).calculate_many(acts).results)  # 60 + 40 t, 100 t
