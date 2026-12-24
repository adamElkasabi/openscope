from __future__ import annotations

from datetime import date

import pytest

from openscope.accounting.domain.energy import energy_mix
from openscope.accounting.domain.inventory import Inventory
from openscope.accounting.domain.models import ActivityRecord
from openscope.factors import FactorRegistry
from openscope.interfaces.library.calculator import Calculator
from openscope.shared.reporting import Scope


def test_year_matching_and_energy() -> None:
    reg = FactorRegistry.dataset("eea-electricity")
    calc = Calculator(reg)

    def act(year: int) -> ActivityRecord:
        return ActivityRecord(activity_id=f"berlin-{year}", quantity=100_000, unit="kWh",
                              scope=Scope.SCOPE_2, factor_id="EEA-DE", site="Berlin",
                              period_end=date(year, 12, 31))  # fmt: skip

    r24 = calc.calculate(act(2024))
    assert r24.factor_id == "EEA-2024-DE" and r24.co2e_kg == pytest.approx(29_100)
    r26 = calc.calculate(act(2026))  # no 2026 value yet: latest earlier year, with a warning
    assert r26.factor_id == "EEA-2025-DE"
    assert any(t.startswith("WARNING: no 2026 edition") for t in r26.trace)
    m = energy_mix(Inventory([r24]))
    assert m.electricity_total == pytest.approx(100)  # MWh, counted for E1-5
