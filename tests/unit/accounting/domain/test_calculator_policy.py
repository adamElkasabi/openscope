"""Pure calculator contract and arithmetic with explicit in-memory dependencies."""

from importlib import resources
from pathlib import Path

import pytest

from openscope.accounting.domain.calculator import (
    BatchResult,
    CalculationError,
    Calculator,
    cat3_kind,
)
from openscope.accounting.domain.models import ActivityRecord
from openscope.factors.domain.models import EmissionFactor
from openscope.factors.domain.registry import FactorRegistry
from openscope.shared.errors import OpenScopeError


class NoReads:
    """Fail if an explicit-factor calculation tries to resolve or read a registry."""

    def get(self, factor_id: str) -> EmissionFactor:
        raise AssertionError("Unexpected factor read")

    def resolve(self, factor_id: str, year: int | None) -> tuple[EmissionFactor, str | None]:
        raise AssertionError("Unexpected factor resolution")

    def __contains__(self, factor_id: object) -> bool:
        raise AssertionError("Unexpected factor membership test")


def test_explicit_factor_math_and_configuration_require_no_io(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    factor = EmissionFactor(
        factor_id="F",
        name="fuel",
        activity_unit="kWh",
        gases={"CO2": 0.2, "CH4": 0.001},
        source="test",
        energy_kwh_per_unit=1,
        energy_source="fossil_fuel",
        biogenic_co2_kg=0.01,
    )
    activity = ActivityRecord(activity_id="a", quantity=2, unit="MWh", scope=1)

    def forbidden(*args: object, **kwargs: object) -> None:
        raise AssertionError("The pure calculator must not load files or packaged factors")

    with monkeypatch.context() as patch:
        patch.setattr("builtins.open", forbidden)
        patch.setattr(Path, "open", forbidden)
        patch.setattr(resources, "files", forbidden)
        reader = NoReads()
        calculator = Calculator(reader, reporting_year=2025)
        value = calculator.calculate(activity, factor)
    assert calculator.registry is reader
    assert value.co2e_kg == pytest.approx(2000 * 0.2 + 2000 * 0.001 * 29.8)
    assert value.gas_kg == {"CO2": 400, "CH4": 2}
    assert value.energy_kwh == 2000 and value.biogenic_co2_kg == 20
    assert "Converted 2 MWh → 2,000 kWh" in value.trace
    assert value.factor_source == "test" and value.data_quality_score == 3


def test_duplicate_activity_ids_fail_before_any_reader_call() -> None:
    activity = ActivityRecord(
        activity_id="duplicate", quantity=1, unit="kg", scope=1, factor_id="F"
    )
    with pytest.raises(OpenScopeError, match="Duplicate activity ids: "):
        Calculator(NoReads()).calculate_many(iter([activity, activity]))


def test_empty_batch_retains_explicit_empty_reader_and_fresh_result_lists() -> None:
    registry = FactorRegistry()
    calculator = Calculator(registry)
    first = calculator.calculate_many(iter(()))
    second = calculator.calculate_many([])
    assert calculator.registry is registry
    assert first.ok and not first.results and not first.derived and not first.cat3_skipped
    assert first.results is not second.results and first.errors is not second.errors
    first.errors.append(CalculationError("a", "test failure"))
    assert not first.ok and second.ok


def test_batch_activities_keeps_original_and_derived_record_identities() -> None:
    given = ActivityRecord(activity_id="a", quantity=1, unit="kg", scope=1)
    derived = ActivityRecord(
        activity_id="derived", quantity=1, unit="kg", scope=3, scope3_category=3
    )
    batch = BatchResult(derived=[derived])
    values = batch.activities(iter([given]))
    assert list(values) == ["a", "derived"]
    assert values["a"] is given and values["derived"] is derived


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        (
            "Well-to-tank fuel",
            ("WTT", "well-to-tank (upstream extraction, processing and transport of the energy)"),
        ),
        ("Transmission losses", ("T&D", "transmission and distribution losses")),
        (
            "WTT transmission",
            ("WTT-T&D", "upstream emissions of energy lost in transmission and distribution"),
        ),
        (
            "Other upstream",
            ("WTT", "well-to-tank (upstream extraction, processing and transport of the energy)"),
        ),
    ],
)
def test_existing_upstream_name_conventions(name: str, expected: tuple[str, str]) -> None:
    factor = EmissionFactor(
        factor_id="UP",
        name=name,
        activity_unit="kWh",
        co2e_kg=1,
        source="test",
    )
    assert cat3_kind(factor) == expected
