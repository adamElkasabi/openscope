import pytest

from openscope import ActivityRecord, Calculator, FactorRegistry, Scope
from openscope.shared.errors import FactorError
from tests.support.builders.desnz.desnz2025 import desnz2025 as desnz2025


def test_bundled_dataset_loads(desnz2025: FactorRegistry) -> None:
    assert len(desnz2025) > 2500
    assert all(f.region == "UK" and f.year == 2025 for f in desnz2025)


def test_bundled_uk_grid_electricity(desnz2025: FactorRegistry) -> None:
    calc = Calculator(desnz2025, gwp_set="AR5")
    r = calc.calculate(
        ActivityRecord(
            activity_id="grid",
            quantity=1000,
            unit="MWh",
            scope=Scope.SCOPE_2,
            factor_id="DESNZ-2025-7_400_4000_5",
        )
    )
    assert r.co2e_t == pytest.approx(177, rel=1e-3)  # published 0.177 kg CO2e/kWh


def test_unknown_dataset() -> None:
    with pytest.raises(FactorError, match="Available"):
        FactorRegistry.dataset("nope")
