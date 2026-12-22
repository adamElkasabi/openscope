"""Calculator uses exactly its three-method read seam, including upstream derivation."""

from typing import NoReturn

import pytest

from openscope.accounting.domain.calculator import Calculator
from openscope.accounting.domain.models import ActivityRecord
from openscope.accounting.domain.ports import FactorReader
from openscope.factors.domain.models import EmissionFactor
from openscope.factors.domain.registry import FactorRegistry
from openscope.shared.errors import FactorError


class FakeReader:
    """Small in-memory test double without registry search, mutation or loading."""

    def __init__(self, values: dict[str, EmissionFactor]) -> None:
        self.values = values
        self.calls: list[tuple[str, object]] = []

    def get(self, factor_id: str) -> EmissionFactor:
        self.calls.append(("get", factor_id))
        if factor_id not in self.values:
            raise FactorError(f"Unknown factor_id '{factor_id}'")
        return self.values[factor_id]

    def resolve(self, factor_id: str, year: int | None) -> tuple[EmissionFactor, str | None]:
        self.calls.append(("resolve", year))
        return self.get(factor_id), "Test reader: explicit factor source"

    def __contains__(self, factor_id: object) -> bool:
        self.calls.append(("contains", factor_id))
        return factor_id in self.values


def _unexpected_default_load() -> NoReturn:
    raise AssertionError("Injected factor readers must not load bundled datasets")


def test_read_only_fake_supports_real_calculation_and_category_three(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "openscope.interfaces.library.calculator.FactorRegistry.bundled", _unexpected_default_load
    )
    direct = EmissionFactor(
        factor_id="DIRECT",
        name="fuel",
        activity_unit="kWh",
        co2e_kg=0.2,
        source="test",
        scope=1,
        cat3_factor_ids=("UP",),
    )
    upstream = EmissionFactor(
        factor_id="UP",
        name="WTT fuel",
        activity_unit="kWh",
        co2e_kg=0.05,
        source="test",
        scope=3,
        scope3_category=3,
    )
    fake = FakeReader({"DIRECT": direct, "UP": upstream})
    reader: FactorReader = fake
    calculator = Calculator(reader, reporting_year=2025, derive_cat3=True)
    batch = calculator.calculate_many(
        [
            ActivityRecord(activity_id="a", quantity=100, unit="kWh", scope=1, factor_id="DIRECT"),
        ]
    )
    assert batch.ok and [r.co2e_kg for r in batch.results] == [20, 5]
    assert batch.results[1].derived_from == "a" and len(batch.derived) == 1
    assert "Test reader: explicit factor source" in batch.results[0].trace
    assert ("resolve", 2025) in fake.calls and ("get", "UP") in fake.calls
    assert calculator.registry is reader
    assert not hasattr(fake, "search") and not hasattr(fake, "from_csv")


def test_injected_empty_registry_does_not_fall_back_to_sample(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "openscope.interfaces.library.calculator.FactorRegistry.bundled", _unexpected_default_load
    )
    empty = FactorRegistry()
    calc = Calculator(empty)
    assert calc.registry is empty
    batch = calc.calculate_many(
        [
            ActivityRecord(activity_id="a", quantity=1, unit="kWh", scope=1, factor_id="missing"),
        ]
    )
    assert not batch.ok and len(batch.errors) == 1 and not batch.results
