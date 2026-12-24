import pytest

from openscope import ActivityRecord, Calculator, FactorRegistry, Scope, Scope3Category
from tests.support.builders.useeio.epa import epa as epa


def test_bundled_dataset_shape(epa: FactorRegistry) -> None:
    assert len(epa) == 1016
    per_gas = [f for f in epa if f.gases]
    assert len(per_gas) == 1005
    assert all(f.activity_unit == "USD" and f.year == 2022 for f in epa)


def test_bundled_factor_matches_published_co2e_under_ar5(epa: FactorRegistry) -> None:
    f = epa.get("USEEIO-1.3-481111")  # scheduled passenger air transportation
    published = float(f.notes.split("published ")[1].split(" ")[0])  # type: ignore[union-attr]
    a = ActivityRecord(
        activity_id="air",
        quantity=1000,
        unit="USD",
        scope=Scope.SCOPE_3,
        scope3_category=Scope3Category.BUSINESS_TRAVEL,
        price_year=2022,
    )
    ar5 = Calculator(epa, gwp_set="AR5").calculate(a, f)
    ar6 = Calculator(epa, gwp_set="AR6").calculate(a, f)
    assert ar5.co2e_kg == pytest.approx(1000 * published, abs=1.0)
    assert ar6.co2e_kg > ar5.co2e_kg
