"""Accounting quality scoring with explicit method, provenance and age references."""

from collections.abc import Iterable

import pytest

from openscope.accounting.domain.models import EmissionResult
from openscope.accounting.domain.quality import score, weighted_score
from openscope.factors.domain.models import EmissionFactor, FactorStatus
from openscope.shared.reporting import CalculationMethod


@pytest.mark.parametrize(
    ("method", "base"),
    [
        (CalculationMethod.SUPPLIER_SPECIFIC, 1),
        (CalculationMethod.HYBRID, 2),
        (CalculationMethod.AVERAGE_DATA, 3),
        (CalculationMethod.SPEND_BASED, 4),
        (CalculationMethod.ESTIMATED, 5),
    ],
)
@pytest.mark.parametrize(
    ("status", "provenance_penalty"),
    [(FactorStatus.REFERENCE, 0), (FactorStatus.CUSTOM, 0), (FactorStatus.ILLUSTRATIVE, 1)],
)
@pytest.mark.parametrize(
    ("year", "age_penalty"),
    [(None, 0), (2019, 1), (2020, 0), (2021, 0), (2025, 0), (2026, 0)],
)
def test_method_provenance_and_strict_age_threshold(
    method: CalculationMethod,
    base: int,
    status: FactorStatus,
    provenance_penalty: int,
    year: int | None,
    age_penalty: int,
) -> None:
    factor = EmissionFactor(
        factor_id="Q",
        name="quality",
        activity_unit="kWh",
        co2e_kg=1,
        source="test",
        status=status,
        year=year,
    )
    assert score(method, factor, 2025) == min(base + provenance_penalty + age_penalty, 5)


@pytest.mark.parametrize("reporting_year", [None, 2020, 2025])
def test_unknown_factor_year_does_not_invent_temporal_penalty(reporting_year: int | None) -> None:
    factor = EmissionFactor(
        factor_id="Q",
        name="quality",
        activity_unit="kWh",
        co2e_kg=1,
        source="test",
    )
    assert score(CalculationMethod.SUPPLIER_SPECIFIC, factor, reporting_year) == 1


def test_no_reporting_year_does_not_infer_one_from_factor() -> None:
    factor = EmissionFactor(
        factor_id="Q",
        name="quality",
        activity_unit="kWh",
        co2e_kg=1,
        source="test",
        year=2000,
    )
    assert score(CalculationMethod.AVERAGE_DATA, factor) == 3


def result(amount: float, quality: int) -> EmissionResult:
    return EmissionResult(
        activity_id="a",
        scope=1,
        scope3_category=None,
        scope2_method=None,
        method="average_data",
        factor_id="f",
        factor_source="test",
        factor_status="reference",
        gwp_set="AR6",
        quantity=1,
        unit="kg",
        converted_quantity=1,
        factor_unit="kg",
        gas_kg={"CO2": amount},
        co2e_kg=amount,
        data_quality_score=quality,
        trace=[],
    )


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ([], None),
        ([(1, 5)], 5.0),
        ([(0, 1), (0, 5)], None),
        ([(100, 1), (300, 5)], 4.0),
        ([(1, 1), (2, 2)], 1.67),
        ([(0, 5), (100, 1)], 1.0),
        ([(-1, 3)], None),
    ],
)
def test_weighted_quality_and_nonpositive_total_contract(
    values: list[tuple[float, int]],
    expected: float | None,
) -> None:
    assert weighted_score(result(amount, quality) for amount, quality in values) == expected


def test_weighting_uses_co2e_not_line_count_and_does_not_mutate_results() -> None:
    values = [result(100, 1), result(300, 5)]
    before = [value.model_dump() for value in values]
    stream: Iterable[EmissionResult] = iter(values)
    assert weighted_score(stream) == 4.0
    assert list(stream) == []
    assert [value.model_dump() for value in values] == before
    assert weighted_score([result(1000, 1), result(3000, 5)]) == 4.0
