from __future__ import annotations

from openscope.accounting.domain.inventory import Inventory
from openscope.accounting.domain.models import ActivityRecord
from openscope.factors import FactorRegistry
from openscope.factors.domain.models import EmissionFactor
from openscope.interfaces.library.calculator import Calculator
from openscope.shared.reporting import Scope
from tests.support.builders.aib.report import _report


def _inventory(*, residual: bool = True, production: bool = True) -> Inventory:
    factors = [f for f in _report().factors
               if (residual or "-RM-" not in f.factor_id)
               and (production or "-PM-" not in f.factor_id)]  # fmt: skip
    plain = EmissionFactor(
        factor_id="GRID",
        name="grid",
        activity_unit="kWh",
        co2e_kg=0.3,
        source="t",
        energy_kwh_per_unit=1,
        energy_source="electricity",
    )
    reg = FactorRegistry([*factors, plain])
    lb = "AIB-2025-PM-DE" if production else "GRID"
    acts = [
        ActivityRecord(activity_id="lb", quantity=1_000_000, unit="kWh", scope=Scope.SCOPE_2,
                       site="Berlin", factor_id=lb),
    ]  # fmt: skip
    if residual:
        acts.append(ActivityRecord(activity_id="mb", quantity=1_000_000, unit="kWh",
                                   scope=Scope.SCOPE_2, site="Berlin",
                                   factor_id="AIB-2025-RM-DE"))  # fmt: skip
    return Inventory(Calculator(reg).calculate_many(acts).results)
