from __future__ import annotations

import pytest
from pydantic import ValidationError

from openscope.pcaf import DENOMINATORS, AssetClass, Exposure, calculate
from tests.support.builders.pcaf.exposure import exposure
from tests.support.builders.pcaf.portfolio import portfolio


def test_known_calculation() -> None:
    p = portfolio()
    result = calculate(p)
    assert result["financed_scope1_tco2e"] == 100
    assert result["financed_scope2_tco2e"] == 20
    assert result["financed_scope3_tco2e"] == 300
    assert result["total_financed_tco2e"] == 420
    assert result["lines"][0]["attribution_factor"] == 0.1
    assert result["lines"][0]["trace"]


@pytest.mark.parametrize("asset_class", list(AssetClass))
def test_all_asset_class_denominators(asset_class: AssetClass) -> None:
    e = exposure()
    e.update(asset_class=asset_class, denominator_type=DENOMINATORS[asset_class])
    assert calculate(portfolio([e]))["financed_scope1_tco2e"] == 100
    e["denominator_type"] = "wrong"
    with pytest.raises(ValidationError):
        Exposure(**e)


@pytest.mark.parametrize(
    "field,value",
    [
        ("outstanding_amount", -1),
        ("outstanding_amount", 1e308),
        ("outstanding_amount", float("inf")),
        ("denominator_amount", 0),
        ("scope1_tco2e", float("nan")),
        ("scope2_tco2e", -5),
        ("data_quality_score", 6),
        ("data_quality_score", 1.5),
        ("outstanding_amount", 1001),
    ],
)
def test_invalid_inputs(field: str, value: object) -> None:
    e = exposure()
    e[field] = value
    with pytest.raises(ValidationError):
        Exposure(**e)


def test_quality_coverage_and_zero() -> None:
    e1 = exposure()
    e2 = exposure()
    e2.update(id="2", outstanding_amount=300, data_quality_score=4, scope3_tco2e=None)
    result = calculate(portfolio([e1, e2]))
    assert result["weighted_data_quality_score"] == 3.5
    assert result["scope3_coverage"] == 0.25
    assert result["lines"][1]["financed_scope3_tco2e"] is None
    e1["outstanding_amount"] = 0
    assert calculate(portfolio([e1]))["weighted_data_quality_score"] is None


def test_duplicate_ids_and_cap() -> None:
    with pytest.raises(ValidationError):
        portfolio([exposure(), exposure()])
    e = exposure()
    e.update(
        asset_class="mortgages",
        denominator_type="property_value_at_origination",
        outstanding_amount=2000,
    )
    assert calculate(portfolio([e]))["lines"][0]["attribution_factor"] == 1
