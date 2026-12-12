"""Complete pre-migration calculator snapshots, old pickles and public defaults."""

import base64
import dataclasses
import inspect
import json
import pickle
from pathlib import Path
from typing import Any

import pytest

import openscope
from openscope import engine as legacy
from openscope.accounting.domain.calculator import BatchResult, CalculationError, Calculator
from openscope.accounting.domain.models import ActivityRecord
from openscope.factors import FactorRegistry as LegacyRegistry
from openscope.factors.domain.models import EmissionFactor
from openscope.factors.domain.registry import FactorRegistry
from openscope.shared.errors import OpenScopeError
from openscope.shared.gwp import GWPSet
from openscope.shared.money import FXTable, PriceIndex, SpendNormaliser


@pytest.fixture(scope="module")
def baseline() -> dict[str, Any]:
    value: object = json.loads(
        (Path(__file__).parent / "fixtures/calculator-before.json").read_text()
    )
    assert isinstance(value, dict)
    return value


@pytest.mark.parametrize("index", range(16))
@pytest.mark.parametrize("calculator_type", [Calculator, legacy.Calculator])
def test_complete_old_batches_errors_traces_and_derivations(
    baseline: dict[str, Any],
    index: int,
    calculator_type: type[Calculator],
) -> None:
    case = baseline["cases"][index]
    factors = [EmissionFactor.model_validate(value) for value in case["factors"]]
    activities = [ActivityRecord.model_validate(value) for value in case["activities"]]
    options = dict(case["options"])
    if case["money"]:
        options["spend_normaliser"] = SpendNormaliser(
            FXTable({(2025, "EUR", "USD"): 1.1}, source="fx.csv"),
            PriceIndex({("USD", 2022): 100, ("USD", 2025): 110}, source="prices.csv"),
        )
    calculator = calculator_type(FactorRegistry(factors), **options)
    actual: dict[str, object]
    try:
        batch = calculator.calculate_many(iter(activities))
    except OpenScopeError as exc:
        actual = {"raised": type(exc).__name__, "message": str(exc)}
    else:
        actual = {
            "results": [r.model_dump(mode="json") for r in batch.results],
            "errors": [dataclasses.asdict(error) for error in batch.errors],
            "derived": [a.model_dump(mode="json") for a in batch.derived],
            "cat3_skipped": batch.cat3_skipped,
            "ok": batch.ok,
            "activities": {
                key: value.model_dump(mode="json")
                for key, value in batch.activities(activities).items()
            },
        }
    assert actual == case["expected"], case["name"]


def test_public_constructor_defaults_and_core_method_identity() -> None:
    assert openscope.Calculator is legacy.Calculator
    assert openscope.BatchResult is legacy.BatchResult is BatchResult
    assert legacy.CalculationError is CalculationError
    assert legacy.Calculator.calculate is Calculator.calculate
    assert legacy.Calculator.calculate_many is Calculator.calculate_many
    assert issubclass(legacy.Calculator, Calculator)
    assert legacy.Calculator.__init__.__annotations__ == {
        "registry": "FactorReader | None",
        "gwp_set": "GWPSet | str",
        "reporting_year": "int | None",
        "spend_normaliser": "SpendNormaliser | None",
        "derive_cat3": "bool",
        "return": "None",
    }
    public = legacy.Calculator()
    assert isinstance(public.registry, LegacyRegistry) and len(public.registry) == 17
    assert public.gwp_set is GWPSet.AR6 and public.reporting_year is None
    assert public.spend_normaliser is None and public.derive_cat3 is False
    assert inspect.signature(Calculator).parameters["registry"].default is inspect.Parameter.empty
    explicit = FactorRegistry()
    normaliser = SpendNormaliser()
    configured = legacy.Calculator(explicit, "AR5", 2025, normaliser, True)
    assert configured.registry is explicit and configured.spend_normaliser is normaliser
    assert configured.gwp_set is GWPSet.AR5 and configured.derive_cat3 is True


def test_real_pre_migration_calculator_and_batch_pickles_load(baseline: dict[str, Any]) -> None:
    calculator = pickle.loads(base64.b64decode(baseline["legacy_pickles"]["Calculator"]))
    batch = pickle.loads(base64.b64decode(baseline["legacy_pickles"]["BatchResult"]))
    error = pickle.loads(base64.b64decode(baseline["legacy_pickles"]["CalculationError"]))
    assert type(calculator) is legacy.Calculator
    assert type(batch) is BatchResult and type(error) is CalculationError
    activity = ActivityRecord.model_validate(baseline["cases"][1]["activities"][0])
    assert calculator.calculate(activity) == batch.results[0]
    assert error == CalculationError("a", "original error")
    assert pickle.loads(pickle.dumps(batch)) == batch
    assert pickle.loads(pickle.dumps(calculator)).calculate(activity) == batch.results[0]
