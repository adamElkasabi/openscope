"""Pre-migration quality/example fingerprints and headline-inventory integration."""

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from openscope.accounting.domain import quality
from openscope.accounting.domain import quality as legacy__quality
from openscope.accounting.domain.calculator import Calculator
from openscope.accounting.domain.inventory import Inventory as Inventory
from openscope.accounting.domain.models import EmissionResult
from openscope.factors.domain.models import EmissionFactor
from openscope.infrastructure.datasets.factors import load_bundled_factors, load_factor_dataset
from openscope.infrastructure.files.activities import read_activities
from openscope.shared.reporting import CalculationMethod


@pytest.fixture(scope="module")
def baseline() -> dict[str, Any]:
    path = Path(__file__).parent / "fixtures/quality-before.json"
    value: object = json.loads(path.read_text())
    assert isinstance(value, dict)
    return value


def test_explicit_legacy_imports_preserve_exact_function_identity() -> None:
    assert legacy__quality.score is quality.score
    assert legacy__quality.weighted_score is quality.weighted_score
    assert set(legacy__quality.__all__) == {"score", "weighted_score"}


def test_full_pre_migration_score_matrix(baseline: dict[str, Any]) -> None:
    for case in baseline["matrix"]:
        factor = EmissionFactor(
            factor_id="Q",
            name="quality",
            activity_unit="kWh",
            co2e_kg=1,
            source="test",
            status=case["status"],
            year=case["factor_year"],
        )
        assert (
            quality.score(
                CalculationMethod(case["method"]),
                factor,
                case["reporting_year"],
            )
            == case["score"]
        )


@pytest.mark.parametrize("name", ["demo_activities.csv", "uk_demo_activities.csv"])
def test_complete_inventory_summaries_results_and_traces_match_baseline(
    name: str,
    baseline: dict[str, Any],
) -> None:
    expected = baseline["examples"][name]
    registry = load_bundled_factors()
    if name == "uk_demo_activities.csv":
        registry = registry.merge(load_factor_dataset("desnz-2025"))
    path = Path(__file__).parents[3] / "examples" / name
    batch = Calculator(
        registry,
        gwp_set=expected["gwp"],
        reporting_year=expected["reporting_year"],
    ).calculate_many(read_activities(path))
    assert batch.ok
    payload = [value.model_dump(mode="json") for value in batch.results]
    fingerprint = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    )
    assert fingerprint.hexdigest() == expected["ordered_result_sha256"]
    summary = json.loads(json.dumps(Inventory(batch.results).summary()))
    assert summary == expected["summary"]


def test_weighting_uses_inventory_headline_not_both_scope_two_methods() -> None:
    def value(identifier: str, amount: float, score: int, **updates: object) -> EmissionResult:
        fields: dict[str, object] = {
            "activity_id": identifier,
            "scope": 2,
            "scope3_category": None,
            "scope2_method": "location_based",
            "method": "average_data",
            "site": "HQ",
            "factor_id": "f",
            "factor_source": "test",
            "factor_status": "reference",
            "gwp_set": "AR6",
            "quantity": 1,
            "unit": "kWh",
            "converted_quantity": 1,
            "factor_unit": "kWh",
            "gas_kg": {"CO2": amount},
            "co2e_kg": amount,
            "data_quality_score": score,
            "trace": [],
        }
        return EmissionResult.model_validate(fields | updates)

    lb = value("lb", 1000, 5)
    mb = value("mb", 200, 1, scope2_method="market_based")
    scope_one = value("s1", 100, 3, scope=1, scope2_method=None)
    inventory = Inventory([lb, mb, scope_one])
    assert {item.activity_id for item in inventory.headline_results()} == {"mb", "s1"}
    assert inventory.data_quality() == 1.67
    assert inventory.data_quality() == quality.weighted_score(inventory.headline_results())
    assert inventory.data_quality() != quality.weighted_score(inventory.results)
