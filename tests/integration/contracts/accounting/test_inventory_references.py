import pytest

from openscope import Inventory
from tests.support.builders.inventory_and_io.inventory import inventory as inventory


def test_scope2_dual_reporting_not_double_counted(inventory: Inventory) -> None:
    s = inventory.summary()
    assert s["scope2_location_tco2e"] == pytest.approx(340)
    assert s["scope2_market_tco2e"] == pytest.approx(175)
    expected_total = s["scope1_tco2e"] + s["scope2_market_tco2e"] + s["scope3_tco2e"]
    assert s["total_tco2e"] == pytest.approx(expected_total, abs=1e-3)


def test_scope3_category_breakdown_sums(inventory: Inventory) -> None:
    by_cat = inventory.scope3_by_category_t()
    assert sum(by_cat.values()) == pytest.approx(inventory.scope3_t())


def test_hotspots_exclude_location_based_duplicates(inventory: Inventory) -> None:
    ids = [r.activity_id for r in inventory.hotspots(3)]
    assert "S2-001" not in ids  # location-based row, superseded by market-based
    assert ids[0] == "S2-003"


def test_data_quality_and_illustrative_share(inventory: Inventory) -> None:
    dq = inventory.data_quality()
    assert dq is not None and 1 <= dq <= 5
    assert 0 < inventory.illustrative_share() < 1
