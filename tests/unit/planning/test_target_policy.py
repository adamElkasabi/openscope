"""Independent target references for milestones, boundaries and readiness policy."""

from dataclasses import replace

import pytest

from openscope.accounting.domain.inventory import Inventory
from openscope.accounting.domain.models import EmissionResult
from openscope.planning.domain.models import Lever, LeverSelector, Scenario
from openscope.planning.domain.pathways import run
from openscope.planning.domain.targets import build
from openscope.shared.validation import Level


def _inventory(scope1: float = 60, scope2: float = 40, scope3: float = 100) -> Inventory:
    return Inventory(
        EmissionResult.model_validate(
            {
                "activity_id": f"s{scope}",
                "scope": scope,
                "scope3_category": 6 if scope == 3 else None,
                "scope2_method": "market_based" if scope == 2 else None,
                "method": "average_data",
                "factor_id": "synthetic",
                "factor_source": "synthetic",
                "factor_status": "reference",
                "gwp_set": "AR6",
                "quantity": 1,
                "unit": "kWh",
                "converted_quantity": 1,
                "factor_unit": "kWh",
                "gas_kg": {"CO2": value * 1000},
                "co2e_kg": value * 1000,
                "data_quality_score": 1,
                "trace": [],
            }
        )
        for scope, value in [(1, scope1), (2, scope2), (3, scope3)]
    )


@pytest.mark.parametrize(
    "base,target,years",
    [
        (2025, 2028, [2028]),
        (2025, 2035, [2030, 2035]),
        (2031, 2042, [2035, 2040, 2042]),
        (2029, 2030, [2030]),
        (2035, 2036, [2036]),
    ],
)
def test_milestones_and_absolute_values_have_independent_reference(
    base: int, target: int, years: list[int]
) -> None:
    inventory = _inventory()
    scenario = Scenario(
        base_year=base, target_year=target, simulations=10, bau_growth_uncertainty=0
    )
    report = build(inventory, scenario, run(inventory, scenario), base)
    scope12, scope3 = report.targets
    assert scope12.scope_shares == {"Scope 1": 0.6, "Scope 2": 0.4}
    assert report.gases == ["CO2"]
    for boundary, rate in [(scope12, 0.042), (scope3, 0.025)]:
        assert [value.year for value in boundary.milestones] == years
        for value in boundary.milestones:
            expected = max(100 * (1 - rate * (value.year - base)), 0)
            assert value.target_tco2e == expected
            assert value.expected_tco2e == 100
            assert value.gap_tco2e == 100 - expected


@pytest.mark.parametrize("share,required", [(0.39, False), (0.40, True), (0.41, True)])
def test_scope3_materiality_threshold_is_inclusive(share: float, required: bool) -> None:
    inventory = _inventory(100 * (1 - share), 0, 100 * share)
    scenario = Scenario(
        base_year=2025,
        target_year=2030,
        target_rate_scope3=0,
        simulations=10,
        bau_growth_uncertainty=0,
    )
    report = build(inventory, scenario, run(inventory, scenario))
    assert ("scope3-target" in {check.code for check in report.checks}) is required


@pytest.mark.parametrize("gap,warning", [(0.049, False), (0.051, True)])
def test_existing_target_gap_threshold_is_not_widened(gap: float, warning: bool) -> None:
    inventory = _inventory(100, 0, 0)
    scenario = Scenario(
        base_year=2025,
        target_year=2030,
        target_rate_scope12=0,
        simulations=10,
        bau_growth_uncertainty=0,
    )
    result = run(inventory, scenario)
    result = replace(result, pathway_scope12=[*result.pathway_scope12[:-1], 100 + gap])
    report = build(inventory, scenario, result)
    assert ("gap-scope12" in {check.code for check in report.checks}) is warning


def test_lever_shares_and_readiness_order_are_not_serialization_policy() -> None:
    inventory = _inventory()
    scenario = Scenario(
        base_year=2025,
        target_year=2035,
        simulations=10,
        bau_growth_uncertainty=0,
        levers=[
            Lever(
                id="gas",
                name="gas",
                selector=LeverSelector(scopes=[1]),
                reduction=1,
                start_year=2026,
                assumptions="Illustrative only",
            ),
            Lever(
                id="air",
                name="air",
                selector=LeverSelector(scopes=[3]),
                reduction=0.2,
                start_year=2026,
            ),
        ],
    )
    report = build(inventory, scenario, run(inventory, scenario), reporting_year=2024)
    gas = next(value for value in report.levers if value.id == "gas")
    air = next(value for value in report.levers if value.id == "air")
    assert gas.scope12_tco2e == 60 and gas.share_of_scope12_reduction == 1
    assert air.scope3_tco2e == 20 and air.share_of_scope3_reduction == 1
    assert {check.code for check in report.checks} == {
        "illustrative-levers",
        "base-year-inventory",
        "gap-scope3",
        "science-based",
    }
    assert report.checks[0].level is Level.BLOCKER
    assert report.checks[-1].level is Level.INFO
    detached = report.as_dict()
    assert detached["checks"] == [
        {"level": check.level.value, "code": check.code, "message": check.message}
        for check in report.checks
    ]
    assert "not a validation" in report.checks[-1].message
    assert any("gross" in value for value in report.basis)
