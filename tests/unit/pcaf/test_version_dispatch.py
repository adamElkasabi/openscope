"""Small independent references for explicit version routing, without a parsing fallback."""

from typing import cast

import pytest

from openscope import pcaf
from openscope.pcaf.application import calculate_portfolio as _v2__calculate_portfolio
from openscope.pcaf.application import calculate_portfolio as current_calculator
from openscope.pcaf.application import calculate_portfolio as pcaf_v2__calculate_portfolio
from openscope.pcaf.dispatch import calculate
from openscope.pcaf.domain import coverage as _v2__coverage
from openscope.pcaf.legacy import v1 as legacy
from openscope.pcaf.schemas import v1, v2
from openscope.pcaf.schemas import v2 as pcaf_v2__v2


def _legacy() -> v1.Portfolio:
    return v1.Portfolio.model_validate(
        {
            "name": "Legacy",
            "reporting_year": 2025,
            "currency": "EUR",
            "exposures": [
                {
                    "id": "a",
                    "name": "a",
                    "asset_class": "business_loans_unlisted_equity",
                    "outstanding_amount": 100,
                    "denominator_type": "total_equity_plus_debt",
                    "denominator_amount": 1000,
                    "scope1_tco2e": 1000,
                    "scope2_tco2e": 200,
                    "scope3_tco2e": None,
                    "data_quality_score": 2,
                    "emissions_year": 2025,
                    "source": "synthetic",
                }
            ],
        }
    )


def _current() -> v2.Portfolio:
    return v2.Portfolio.model_validate(
        {
            "schema_version": 2,
            "standard_edition": v2.EDITION,
            "name": "Explicit exclusion",
            "reporting_date": "2025-12-31",
            "currency": "EUR",
            "total_portfolio_outstanding": 100,
            "consolidation": "operational_control",
            "boundary_description": "Synthetic perimeter",
            "base_year_recalculation_policy": "Synthetic policy",
            "significance_threshold_percent": 5,
            "exposures": [
                {
                    "status": "excluded",
                    "id": "a",
                    "name": "Unsupported",
                    "asset_class": "sub_sovereign_debt",
                    "reason": "Unsupported method",
                    "outstanding": {
                        "amount": 100,
                        "currency": "EUR",
                        "as_of": "2025-12-31",
                        "source": "Synthetic balance",
                    },
                }
            ],
        }
    )


@pytest.mark.parametrize("version", [1, 2])
def test_dispatch_calls_one_original_calculator_with_the_same_object(
    version: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    called: list[tuple[int, object]] = []
    expected: dict[str, object] = {"sentinel": version}

    def old(portfolio: v1.Portfolio) -> dict[str, object]:
        called.append((1, portfolio))
        return expected

    def current(portfolio: v2.Portfolio) -> dict[str, object]:
        called.append((2, portfolio))
        return expected

    monkeypatch.setattr(legacy, "calculate", old)
    monkeypatch.setattr(current_calculator, "calculate", current)
    portfolio = _legacy() if version == 1 else _current()
    assert calculate(portfolio) is expected
    assert len(called) == 1 and called[0][0] == version and called[0][1] is portfolio


@pytest.mark.parametrize("value", [None, {}, {"schema_version": 2}, object(), "2"])
def test_dispatch_never_parses_or_infers_an_unvalidated_version(value: object) -> None:
    with pytest.raises(TypeError, match="validated PCAF v1 or v2"):
        calculate(cast(v1.Portfolio | v2.Portfolio, value))


def test_historical_default_is_exact_legacy_not_an_implicit_upgrade() -> None:
    assert pcaf.Portfolio is v1.Portfolio
    assert pcaf.Exposure is v1.Exposure
    assert pcaf.calculate is legacy.calculate
    assert pcaf_v2__v2.Portfolio is v2.Portfolio
    assert pcaf_v2__calculate_portfolio.calculate is _v2__calculate_portfolio.calculate
    result = calculate(_legacy())
    assert result["financed_scope1_tco2e"] == 100
    assert result["financed_scope2_tco2e"] == 20
    assert result["scope3_coverage"] == 0
    assert result["schema_version"] == 1
    assert result["calculation_complete"] is False
    assert "migration_required" in result


def test_unsupported_excluded_balance_stays_in_v2_perimeter_not_method_coverage() -> None:
    result = calculate(_current())
    assert result["schema_version"] == 2
    assert result["outstanding_amount"] == 100
    assert result["excluded_outstanding_amount"] == 100
    assert result["coverage"] == 0
    assert result["weighted_data_quality_score"] is None
    assert result["calculation_complete"] is False
    assert result["filing_compliant"] is False
    assert len(pcaf.AssetClass) == 7
    assert "sub_sovereign_debt" in _v2__coverage.coverage_matrix()["unsupported_asset_classes"]
