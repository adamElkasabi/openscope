"""Independent oracles: expected values are hand-calculated in reference/carbon_cases.json."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from openscope import ActivityRecord, Calculator, EmissionFactor, FactorRegistry, Inventory
from openscope.reporting.application.build_disclosure import build as build
from openscope.reporting.domain.models import Period as Period
from openscope.shared.errors import OpenScopeError
from openscope.shared.reporting import Scope2Method, Scope3Category

CASE = json.loads((Path(__file__).parent / "reference/carbon_cases.json").read_text())


def factor(**kwargs: Any) -> EmissionFactor:
    return EmissionFactor(
        factor_id="ref",
        name="Synthetic independent reference",
        activity_unit="kg",
        source="Hand-calculated audit case",
        **kwargs,
    )


@pytest.mark.parametrize("gwp", ["AR5", "AR6"])
def test_independent_per_gas_unit_conversion(gwp: str) -> None:
    f = factor(gases=CASE["gas_factor"])
    a = ActivityRecord(activity_id="gas", quantity=2, unit="t", scope=1)
    r = Calculator(gwp_set=gwp).calculate(a, f)
    assert r.co2e_kg == pytest.approx(CASE[f"expected_{gwp.lower()}_kg"], abs=1e-9)
    assert r.factor_source == "Hand-calculated audit case"
    assert r.trace and r.factor_id == f.factor_id


def test_independent_aggregation_disclosure_and_no_scope2_double_count() -> None:
    calc = Calculator(gwp_set="AR6")
    results = [
        calc.calculate(
            ActivityRecord(activity_id="gas", quantity=2, unit="t", scope=1),
            factor(gases=CASE["gas_factor"]),
        )
    ]
    for method, value in [("location_based", 0.2), ("market_based", 0.01)]:
        results.append(
            calc.calculate(
                ActivityRecord(
                    activity_id=method,
                    scope=2,
                    quantity=1000,
                    unit="kWh",
                    scope2_method=method,
                    site="one",
                ),
                EmissionFactor(
                    factor_id=method,
                    name=method,
                    activity_unit="kWh",
                    co2e_kg=value,
                    source="Hand-calculated audit case",
                ),
            )
        )
    results.append(
        calc.calculate(
            ActivityRecord(
                activity_id="spend", scope=3, scope3_category=1, quantity=10, unit="USD"
            ),
            EmissionFactor(
                factor_id="spend",
                name="spend",
                activity_unit="USD",
                co2e_kg=2,
                source="Hand-calculated audit case",
            ),
        )
    )
    inv = Inventory(results)
    assert inv.total_t() == pytest.approx(CASE["expected_total_market_tonnes"])
    assert inv.total_t(Scope2Method.LOCATION_BASED) == pytest.approx(
        CASE["expected_total_location_tonnes"]
    )
    rows = {r.key: r.current for r in build(Period(inv, 2025, "AR6")).rows}
    assert rows["scope1"] == pytest.approx(7.142)
    assert rows["scope2_location"] == 0.2
    assert rows["scope2_market"] == 0.01
    assert rows["scope3"] == 0.02


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_reject_nonfinite_at_input_boundary(value: object) -> None:
    with pytest.raises(ValidationError):
        ActivityRecord(activity_id="bad", quantity=value, unit="kg", scope=1)
    with pytest.raises(ValidationError):
        factor(co2e_kg=value)
    with pytest.raises(ValidationError):
        factor(gases={"CO2": value})


def test_duplicate_ids_cannot_corrupt_audit_mapping() -> None:
    a = ActivityRecord(activity_id="duplicate", quantity=1, unit="kg", scope=1, factor_id="ref")
    calc = Calculator(FactorRegistry([factor(co2e_kg=3)]))
    with pytest.raises(OpenScopeError, match="[Dd]uplicate"):
        calc.calculate_many([a, a.model_copy(update={"quantity": 2})])


def test_partial_site_market_coverage_cannot_be_disclosure_ready() -> None:
    calc = Calculator()
    results = []
    for method, quantity in [("location_based", 1000), ("market_based", 100)]:
        results.append(
            calc.calculate(
                ActivityRecord(
                    activity_id=method,
                    quantity=quantity,
                    unit="kWh",
                    scope=2,
                    scope2_method=method,
                    site="same site",
                ),
                EmissionFactor(
                    factor_id=method,
                    name=method,
                    activity_unit="kWh",
                    co2e_kg=0.2,
                    source="Independent case",
                ),
            )
        )
    d = build(Period(Inventory(results), 2025, "AR6"))
    assert not d.ready
    assert any(c.code == "scope2-coverage-gap" for c in d.checks)


@pytest.mark.parametrize("net_revenue", [-1, 0, float("inf"), float("nan")])
def test_library_disclosure_rejects_invalid_financial_denominator(net_revenue: float) -> None:
    with pytest.raises(ValueError, match="revenue"):
        build(Period(Inventory([]), 2025, "AR6"), net_revenue=net_revenue)


def test_independent_pcaf_reference_all_seven_attribution_bases() -> None:
    from openscope.pcaf import DENOMINATORS, Portfolio, calculate

    ref = CASE["pcaf"]
    for asset, basis in DENOMINATORS.items():
        portfolio = Portfolio.model_validate(
            {
                "name": "Independent reference",
                "reporting_year": 2025,
                "currency": "EUR",
                "exposures": [
                    {
                        "id": "one",
                        "name": "Borrower",
                        "asset_class": asset,
                        "outstanding_amount": ref["outstanding"],
                        "denominator_type": basis,
                        "denominator_amount": ref["denominator"],
                        "scope1_tco2e": ref["scope1"],
                        "scope2_tco2e": ref["scope2"],
                        "scope3_tco2e": ref["scope3"],
                        "data_quality_score": 2,
                        "emissions_year": 2025,
                        "source": "Independent reference",
                    }
                ],
            }
        )
        result = calculate(portfolio)
        for scope in (1, 2, 3):
            assert result[f"financed_scope{scope}_tco2e"] == ref[f"expected_s{scope}"]
        assert result["total_financed_tco2e"] == ref["expected_total"]


@pytest.mark.parametrize("category", range(1, 16))
def test_scope3_category_representability_is_not_full_methodology_coverage(category: int) -> None:
    result = Calculator().calculate(
        ActivityRecord(
            activity_id="category", scope=3, scope3_category=category, quantity=2, unit="kg"
        ),
        factor(co2e_kg=1),
    )
    assert Inventory([result]).scope3_by_category_t()[Scope3Category(category)] == 0.002
