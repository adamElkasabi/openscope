"""Independent synthetic references for direct planning math, not migration snapshots."""

import math
import random

import pytest

from openscope.accounting.domain.inventory import Inventory
from openscope.accounting.domain.models import EmissionResult
from openscope.planning.domain.models import Lever, LeverSelector, Scenario
from openscope.planning.domain.pathways import capital_recovery_factor, run
from openscope.shared.reporting import Scope2Method


def _row(aid: str, scope: int, tonnes: float, **changes: object) -> EmissionResult:
    return EmissionResult.model_validate(
        {
            "activity_id": aid,
            "scope": scope,
            "scope3_category": 6 if scope == 3 else None,
            "scope2_method": "location_based" if scope == 2 else None,
            "method": "average_data",
            "factor_id": "synthetic",
            "factor_source": "synthetic",
            "factor_status": "reference",
            "gwp_set": "AR6",
            "quantity": 1,
            "unit": "kWh",
            "converted_quantity": 1,
            "factor_unit": "kWh",
            "gas_kg": {"CO2": tonnes * 1000},
            "co2e_kg": tonnes * 1000,
            "data_quality_score": 1,
            "trace": [],
        }
        | changes
    )


@pytest.mark.parametrize("reduction", [0.0, 0.25, 0.5, 1.0])
def test_two_overlapping_levers_have_independent_multiplicative_reference(reduction: float) -> None:
    inventory = Inventory([_row("gas", 1, 100)])
    levers = [
        Lever(
            id=name,
            name=name,
            selector=LeverSelector(),
            reduction=reduction,
            start_year=2026,
            annual_opex_change=cost,
        )
        for name, cost in [("expensive", 100), ("saving", -100)]
    ]
    result = run(
        inventory,
        Scenario(
            base_year=2025,
            target_year=2030,
            levers=levers,
            simulations=10,
            bau_growth_uncertainty=0,
        ),
    )
    assert result.pathway[-1] == 100 * (1 - reduction) ** 2
    assert sum(lv.abatement_tco2e for lv in result.levers) == 100 - result.pathway[-1]
    # With zero reduction both stand-alone MACs are infinite: IDs break the tie.
    assert [lv.id for lv in result.levers] == (
        ["expensive", "saving"] if reduction == 0 else ["saving", "expensive"]
    )


def test_dual_reporting_uses_market_plus_fallback_not_both_methods() -> None:
    inventory = Inventory(
        [
            _row("lb", 2, 80, site="paired"),
            _row("mb", 2, 20, site="paired", scope2_method=Scope2Method.MARKET_BASED),
            _row("fallback", 2, 10, site="location-only"),
            _row("air", 3, 100),
        ]
    )
    result = run(
        inventory,
        Scenario(base_year=2025, target_year=2030, simulations=10, bau_growth_uncertainty=0),
    )
    assert result.base_tco2e == 130
    assert result.scope12.base_tco2e == 30
    assert result.scope3.base_tco2e == 100
    assert result.scope12.target_tco2e == 30 * (1 - 0.042 * 5)
    assert result.scope3.target_tco2e == 100 * (1 - 0.025 * 5)


def test_monte_carlo_quantiles_have_independently_replayed_random_draws() -> None:
    lever = Lever(
        id="a",
        name="a",
        selector=LeverSelector(),
        reduction=0.5,
        reduction_low=0.1,
        reduction_high=0.9,
        start_year=2026,
    )
    result = run(
        Inventory([_row("gas", 1, 100)]),
        Scenario(
            base_year=2025,
            target_year=2026,
            simulations=10,
            seed=6042,
            bau_growth_uncertainty=0,
            levers=[lever],
        ),
    )
    rng = random.Random(6042)
    finals = []
    for _ in range(10):
        reduction = rng.triangular(0.1, 0.9, 0.5)
        for _scope in (1, 2, 3):
            rng.uniform(0, 0)
        finals.append(100 * (1 - reduction))
    ordered = sorted(finals)
    for q, series in [(0.1, result.p10), (0.5, result.p50), (0.9, result.p90)]:
        position = 9 * q
        lo, hi = math.floor(position), math.ceil(position)
        expected = ordered[lo] + (ordered[hi] - ordered[lo]) * (position - lo)
        assert series[-1] == expected
    assert result.probability_meets_target == sum(v <= 95.8 + 1e-9 for v in finals) / 10


@pytest.mark.parametrize("rate,years", [(0, 10), (0.08, 20), (1, 5)])
def test_capital_recovery_factor_matches_discounted_annuity(rate: float, years: int) -> None:
    present_value_of_payments = sum(1 / (1 + rate) ** year for year in range(1, years + 1))
    assert capital_recovery_factor(rate, years) == pytest.approx(
        1 / present_value_of_payments, rel=1e-14
    )
