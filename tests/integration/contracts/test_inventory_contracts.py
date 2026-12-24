"""Complete pre-migration inventory captures and genuine legacy pickle replay."""

import json
import pickle
from pathlib import Path
from typing import Any

import pytest

import openscope
from openscope.accounting.domain import inventory as legacy__inventory
from openscope.accounting.domain.inventory import Inventory
from openscope.accounting.domain.models import EmissionResult
from openscope.shared.reporting import Scope2Method
from tests.support.contracts.assertions import assert_snapshot_equal
from tests.support.contracts.compatibility import historical_pickle_boundary

_BASELINE: dict[str, Any] = json.loads(
    (Path(__file__).parent / "fixtures/inventory-before.json").read_text()
)


# Only sum()-based totals and their derived share vary across Python 3.11/3.12+.
# Categories, quality, rendered summaries and every structural value stay exact.
_SUM_PATHS = frozenset(
    (name,)
    for name in (
        "scope1_t",
        "scope2_default_t",
        "scope2_location_t",
        "scope2_market_t",
        "scope3_t",
        "total_default_t",
        "total_location_t",
        "illustrative_share",
    )
)


def _snapshot(inv: Inventory) -> dict[str, Any]:
    def ids(rows: list[EmissionResult]) -> list[str]:
        return [row.activity_id for row in rows]

    return {
        "scope1_t": inv.scope1_t(),
        "scope2_default_t": inv.scope2_t(),
        "scope2_location_t": inv.scope2_t(Scope2Method.LOCATION_BASED),
        "scope2_market_t": inv.scope2_t(Scope2Method.MARKET_BASED),
        "fallback_sites": inv.scope2_market_fallback_sites(),
        "coverage_gaps": inv.scope2_coverage_gaps(),
        "has_market_based": inv.has_market_based(),
        "scope3_t": inv.scope3_t(),
        "categories": {str(key.value): value for key, value in inv.scope3_by_category_t().items()},
        "total_default_t": inv.total_t(),
        "total_location_t": inv.total_t(Scope2Method.LOCATION_BASED),
        "headline": ids(inv.headline_results()),
        "hotspots": {str(n): ids(inv.hotspots(n)) for n in [-1, 0, 1, 2, 10, 100]},
        "quality": inv.data_quality(),
        "illustrative_share": inv.illustrative_share(),
        "summary": inv.summary(),
    }


def test_inventory_imports_are_one_exact_class_with_no_compatibility_subclass() -> None:
    assert openscope.Inventory is Inventory
    assert legacy__inventory.Inventory is Inventory
    assert Inventory.__module__ == "openscope.accounting.domain.inventory"
    assert legacy__inventory.__all__ == ["Inventory"]
    assert Inventory.__bases__ == (object,)


@pytest.mark.parametrize("case", _BASELINE["cases"], ids=lambda case: str(case["name"]))
def test_complete_original_inventory_output(case: dict[str, Any]) -> None:
    rows = [EmissionResult.model_validate(row) for row in case["results"]]
    # A one-shot iterable exercises materialization, including the empty inventory.
    inventory = Inventory(iter(rows))
    assert_snapshot_equal(_snapshot(inventory), case["expected"], float_paths=_SUM_PATHS)
    assert all(actual is original for actual, original in zip(inventory.results, rows, strict=True))


def test_genuine_legacy_pickle_lookup_and_new_canonical_pickle_round_trip() -> None:
    inventory = historical_pickle_boundary(_BASELINE["legacy_inventory_pickle"])
    if inventory is None:
        return
    assert type(inventory) is Inventory
    assert_snapshot_equal(
        _snapshot(inventory), _BASELINE["legacy_inventory_expected"], float_paths=_SUM_PATHS
    )
    restored = pickle.loads(pickle.dumps(inventory, protocol=4))
    assert type(restored) is Inventory
    assert _snapshot(restored) == _snapshot(inventory)
