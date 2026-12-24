import pytest

from openscope import (
    ActivityRecord,
    Calculator,
    EmissionFactor,
    FactorRegistry,
    Inventory,
    Scope,
    Scope2Method,
)
from openscope.shared.money import SpendNormalisationError, SpendNormaliser
from tests.support.builders.money.constants import FACTOR, FX, PRICES
from tests.support.builders.money.spend import spend


def test_engine_applies_normalisation() -> None:
    calc = Calculator(FactorRegistry(), spend_normaliser=SpendNormaliser(FX, PRICES))
    r = calc.calculate(spend(), FACTOR)
    assert r.co2e_kg == pytest.approx(1000 * 1.10 * 100 / 110 * 0.5)
    assert any(t.startswith("FX:") for t in r.trace)
    assert any(t.startswith("Price year:") for t in r.trace)


def test_currency_mismatch_without_normaliser_is_error() -> None:
    with pytest.raises(SpendNormalisationError, match="exchange rates"):
        Calculator(FactorRegistry()).calculate(spend(), FACTOR)


def test_year_mismatch_without_normaliser_warns() -> None:
    r = Calculator(FactorRegistry()).calculate(spend(unit="USD"), FACTOR)
    assert r.co2e_kg == pytest.approx(500)
    assert any("inflation is not removed" in t for t in r.trace)


def test_spend_year_defaults_to_period() -> None:
    a = spend(price_year=None, period_start="2024-01-01", period_end="2024-12-31")
    assert a.spend_year == 2024


def test_market_based_falls_back_to_location_for_uncovered_sites() -> None:
    lb = EmissionFactor(
        factor_id="LB", name="grid", activity_unit="kWh", co2e_kg=0.2, source="t",
        scope2_method=Scope2Method.LOCATION_BASED,
    )  # fmt: skip
    mb = EmissionFactor(
        factor_id="MB", name="contract", activity_unit="kWh", co2e_kg=0.0, source="t",
        scope2_method=Scope2Method.MARKET_BASED,
    )  # fmt: skip
    calc = Calculator(FactorRegistry([lb, mb]))

    def row(i: str, site: str, fid: str) -> ActivityRecord:
        return ActivityRecord(
            activity_id=i, quantity=1000, unit="kWh", scope=Scope.SCOPE_2, site=site, factor_id=fid
        )

    inv = Inventory(
        calc.calculate_many(
            [row("a-lb", "A", "LB"), row("a-mb", "A", "MB"), row("b-lb", "B", "LB")]
        ).results
    )
    assert inv.scope2_t(Scope2Method.LOCATION_BASED) == pytest.approx(0.4)
    assert inv.scope2_t(Scope2Method.MARKET_BASED) == pytest.approx(0.2)  # A=0 + B fallback
    assert inv.scope2_market_fallback_sites() == ["B"]
    assert {r.activity_id for r in inv.headline_results()} == {"a-mb", "b-lb"}
