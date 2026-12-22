"""Independent readiness ordering, fresh projections and comparative assembly checks."""

import pytest

from openscope.accounting.domain.inventory import Inventory
from openscope.accounting.domain.models import EmissionResult
from openscope.factors.domain.models import FactorStatus
from openscope.reporting.application.build_disclosure import build as build
from openscope.reporting.domain.basis import basis_of_preparation
from openscope.reporting.domain.models import Framework, Period
from openscope.reporting.domain.readiness import energy_checks, readiness_checks
from openscope.shared.reporting import CalculationMethod, EnergySource, Scope
from openscope.shared.validation import Level


@pytest.mark.parametrize("framework", [Framework.ESRS, Framework.ISSB])
def test_empty_inventory_preserves_stable_severity_order(framework: Framework) -> None:
    period = Period(Inventory([]), None, "AR5")
    checks = readiness_checks(
        framework,
        period,
        errors=2,
        net_revenue=None,
        ets_share=None,
        prior=None,
    )
    expected = ["calculation-errors", "gwp-version", "no-scope2"]
    if framework == Framework.ESRS:
        expected += ["net-revenue"]
    expected += ["scope3-categories", "comparatives", "biogenic-co2"]
    if framework == Framework.ESRS:
        expected += ["self-generated-renewables"]
    assert [c.code for c in checks] == expected
    assert checks[0].level == Level.BLOCKER


@pytest.mark.parametrize("year", [None, 0, 2025])
def test_energy_labels_and_returned_lists_are_fresh(year: int | None) -> None:
    period = Period(Inventory([]), year)
    first = energy_checks(period)
    assert len(first) == 1
    assert first[0].message.startswith(f"{year or 'Undated period'}: ")
    first.clear()
    assert len(energy_checks(period)) == 1
    basis = basis_of_preparation(period, Framework.ESRS)
    basis.clear()
    assert basis_of_preparation(period, Framework.ESRS)


def test_basis_reads_live_metadata_without_caching_or_altering_inventory() -> None:
    period = Period(Inventory([]), None)
    before = basis_of_preparation(period, Framework.ESRS)
    period.gwp_set = "AR5"
    after = basis_of_preparation(period, Framework.ESRS, period_grid=True)
    assert "as set per factor" in before[1]
    assert "AR5" in after[1]
    assert "then the stated supplier or grid mix" not in before[-1]
    assert "then the stated supplier or grid mix" in after[-1]
    assert period.inventory.results == []


def test_comparative_energy_warnings_append_after_current_checks_in_period_order() -> None:
    result = EmissionResult(
        activity_id="unknown-fuel",
        scope=Scope.SCOPE_1,
        scope3_category=None,
        scope2_method=None,
        method=CalculationMethod.AVERAGE_DATA,
        factor_id="reference",
        factor_source="Reference",
        factor_status=FactorStatus.REFERENCE,
        gwp_set="AR6",
        quantity=1,
        unit="kg",
        converted_quantity=1,
        factor_unit="kg",
        gas_kg={"CO2": 1},
        co2e_kg=1,
        data_quality_score=2,
        trace=[],
        energy_source=EnergySource.FOSSIL_FUEL,
        energy_kwh=None,
    )
    current = Period(Inventory([]), 2025)
    prior = Period(Inventory([result]), 2024)
    base = Period(Inventory([result]), 2020)
    report = build(current, prior=prior, base=base)
    tail = report.checks[-4:]
    assert [c.code for c in tail] == [
        "energy-incomplete",
        "self-generated-renewables",
        "energy-incomplete",
        "self-generated-renewables",
    ]
    assert [c.message.split(":", 1)[0] for c in tail] == ["2024", "2024", "2020", "2020"]
    assert report.checks[-5].level == Level.INFO
    assert tail[0].level == Level.WARNING  # Do not globally re-sort comparative warnings.
    assert not any(
        c.code.startswith("energy-")
        for c in build(
            current,
            framework=Framework.ISSB,
            prior=prior,
            base=base,
        ).checks
    )
