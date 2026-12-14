"""Independent ratio, warning-order and sovereign-boundary arithmetic expectations."""

from dataclasses import dataclass
from datetime import date

import pytest

from openscope.pcaf.domain.attribution import (
    attribution_factor,
    finance_scope3,
    finance_scopes,
    sovereign_supplementary_values,
)


@dataclass(frozen=True)
class Valuation:
    basis: str = "total_equity_plus_debt"
    currency: str = "EUR"
    as_of: date = date(2025, 12, 31)
    amount: float | None = None
    equity: float | None = 200
    debt: float | None = 800
    common_market_cap: float | None = None
    preferred_market_cap: float | None = None
    minority_interest: float | None = None
    fallback_reason: str | None = None
    first_accounting_date: date | None = None

    def value(self) -> float:
        return 1000


def test_explicit_fx_ratio_is_not_capped_and_does_not_mutate_valuation() -> None:
    valuation = Valuation()
    ratio, warnings = attribution_factor(
        1000,
        valuation=valuation,
        converted_denominator=500,
        reporting_year=2025,
        corporate=True,
        unlisted_equity=False,
        direct=False,
    )
    assert ratio == 2
    assert warnings == ["Attribution exceeds 100%; not silently capped; review financial inputs"]
    assert valuation == Valuation()
    assert finance_scopes(100, 200, ratio=ratio, direct=False) == (200, 400)


@pytest.mark.parametrize("equity_investment,ratio", [(False, 0.1), (True, 0.0)])
def test_negative_equity_adjustment_does_not_invent_equity_allocation(
    equity_investment: bool,
    ratio: float,
) -> None:
    actual, warnings = attribution_factor(
        100,
        valuation=Valuation(equity=-500),
        converted_denominator=1000,
        reporting_year=2025,
        corporate=True,
        unlisted_equity=equity_investment,
        direct=False,
    )
    assert actual == ratio
    assert warnings == ["Negative equity set to zero in the denominator"] + (
        ["No emissions attributed to negative-equity equity investment"]
        if equity_investment
        else []
    )


@pytest.mark.parametrize("amount,expected", [(0, 0.0), (100, 1.0)])
def test_unknown_vehicle_value_retains_conservative_or_repaid_branch(
    amount: float,
    expected: float,
) -> None:
    ratio, warnings = attribution_factor(
        amount,
        valuation=None,
        converted_denominator=1000,
        reporting_year=2025,
        corporate=False,
        unlisted_equity=False,
        direct=False,
    )
    assert ratio == expected
    assert warnings == ["Unknown vehicle origination value: conservative 100% attribution"]


def test_direct_proxy_is_not_a_fabricated_attribution_ratio() -> None:
    assert attribution_factor(
        100,
        valuation=None,
        converted_denominator=1000,
        reporting_year=2025,
        corporate=True,
        unlisted_equity=False,
        direct=True,
    ) == (None, [])
    assert finance_scopes(10, 20, ratio=None, direct=True) == (10, 20)
    with pytest.raises(ValueError) as caught:
        finance_scope3(None, 100)
    assert str(caught.value) == "Scope 3 attribution requires a known valuation denominator"


def test_original_warning_order_and_fresh_result_lists() -> None:
    valuation = Valuation(
        equity=-500,
        as_of=date(2024, 12, 31),
        basis="latest_property_value_frozen",
        fallback_reason="Explicit original evidence",
    )

    def run() -> tuple[float | None, list[str]]:
        return attribution_factor(
            2000,
            valuation=valuation,
            converted_denominator=1000,
            reporting_year=2025,
            corporate=True,
            unlisted_equity=False,
            direct=False,
        )

    # Synthetic structural inputs exercise ordering; schema eligibility is tested separately.
    ratio, warnings = run()
    assert ratio == 2
    assert warnings == [
        "Negative equity set to zero in the denominator",
        "Financial valuation predates reporting year; review latest availability",
        "Fallback property value must remain frozen across future snapshots",
        "Valuation fallback: Explicit original evidence",
        "Attribution exceeds 100%; not silently capped; review financial inputs",
    ]
    again = run()[1]
    assert again == warnings and again is not warnings


@pytest.mark.parametrize("ratio", [0.0, 0.1, 2.0])
def test_scope3_uses_known_uncapped_ratio(ratio: float) -> None:
    assert finance_scope3(ratio, 1000) == ratio * 1000


def test_sovereign_gross_lulucf_and_consumption_are_not_merged() -> None:
    assert finance_scopes(1000, 200, ratio=0.1, direct=False) == (100, 20)
    assert sovereign_supplementary_values(
        0.1,
        1000,
        lulucf_net_tco2e=-100,
        consumption_tco2e=1400,
    ) == (90, 140)
    assert sovereign_supplementary_values(
        0.1,
        1000,
        lulucf_net_tco2e=None,
        consumption_tco2e=None,
    ) == (None, None)
