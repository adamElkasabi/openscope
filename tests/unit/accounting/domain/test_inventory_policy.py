"""Independent direct aggregation expectations, including dual-reporting boundaries."""

import builtins
from importlib import resources
from typing import NoReturn

import pytest

from openscope.accounting.domain.inventory import Inventory
from openscope.accounting.domain.models import EmissionResult
from openscope.shared.reporting import Scope2Method, Scope3Category


def _value(identifier: str, amount: float, **updates: object) -> EmissionResult:
    fields: dict[str, object] = {
        "activity_id": identifier,
        "scope": 1,
        "scope3_category": None,
        "scope2_method": None,
        "method": "average_data",
        "site": "HQ",
        "factor_id": "F",
        "factor_source": "independent test",
        "factor_status": "reference",
        "gwp_set": "AR6",
        "quantity": 100,
        "unit": "kWh",
        "converted_quantity": 100,
        "factor_unit": "kWh",
        "gas_kg": {"CO2": amount},
        "co2e_kg": amount,
        "data_quality_score": 2,
        "trace": [],
    }
    return EmissionResult.model_validate(fields | updates)


def test_explicit_results_aggregate_without_files_or_resources() -> None:
    # Construct before trapping I/O so the test covers the inventory, not Pydantic setup.
    rows = [
        _value("s1", 1000),
        _value("lb", 2000, scope=2, scope2_method="location_based", data_quality_score=5),
        _value("mb", 200, scope=2, scope2_method="market_based", data_quality_score=1),
        _value("fallback", 500, scope=2, scope2_method="location_based", site="Branch"),
        _value("s3", 3000, scope=3, scope3_category=6, factor_status="illustrative"),
    ]

    def forbidden(*args: object, **kwargs: object) -> NoReturn:
        raise AssertionError("inventory attempted I/O")

    # Keep the patch local; pytest's own report/cache writes must not be trapped.
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(builtins, "open", forbidden)
        patch.setattr(resources, "files", forbidden)
        inventory = Inventory(iter(rows))
        assert inventory.scope1_t() == 1
        assert inventory.scope2_t() == 2.5
        assert inventory.scope2_t(Scope2Method.MARKET_BASED) == 0.7
        assert inventory.scope3_t() == 3
        assert inventory.total_t() == 4.7
        assert inventory.total_t(Scope2Method.LOCATION_BASED) == 6.5
        assert inventory.scope2_market_fallback_sites() == ["Branch"]
        assert inventory.scope2_coverage_gaps() == []
        assert inventory.data_quality() == 1.96  # (1000*2 + 200*1 + 500*2 + 3000*2)/4700
        assert inventory.illustrative_share() == 3000 / 4700
        assert inventory.summary()["line_items"] == 5
        assert [r.activity_id for r in inventory.headline_results()] == [
            "s1",
            "s3",
            "mb",
            "fallback",
        ]
        assert inventory.hotspots(1) == [rows[-1]]


def test_materialization_retains_references_and_existing_mutability() -> None:
    row = _value("a", 1000)
    source = [row]
    inventory = Inventory(iter(source))
    source.clear()
    assert inventory.results == [row]
    assert inventory.results[0] is row
    row.co2e_kg = 2000
    assert inventory.scope1_t() == 2
    inventory.results.append(_value("b", 1000))
    assert inventory.total_t() == 3
    assert inventory.headline_results() is not inventory.results


@pytest.mark.parametrize("unknown", [False, True])
def test_partial_market_coverage_is_not_filled_with_extra_location_lines(unknown: bool) -> None:
    lb = _value("lb", 1000, scope=2, scope2_method="location_based", quantity=100)
    mb = _value(
        "mb",
        100,
        scope=2,
        scope2_method="market_based",
        quantity=50,
        unit="kg" if unknown else "kWh",
    )
    inventory = Inventory([lb, mb])
    assert inventory.scope2_coverage_gaps() == ["HQ"]
    assert inventory.scope2_market_fallback_sites() == []
    assert inventory.scope2_t(Scope2Method.MARKET_BASED) == 0.1
    assert inventory.headline_results() == [mb]


def test_explicit_energy_precedes_unconvertible_quantity_and_unit_conversion() -> None:
    lb = _value("lb", 1000, scope=2, scope2_method="location_based", quantity=0.1, unit="MWh")
    mb = _value("mb", 100, scope=2, scope2_method="market_based", unit="kg", energy_kwh=100)
    assert Inventory([lb, mb]).scope2_coverage_gaps() == []
    mb.energy_kwh = 99
    assert Inventory([lb, mb]).scope2_coverage_gaps() == ["HQ"]


def test_sorted_category_totals_exclude_unassigned_but_scope_total_does_not() -> None:
    inventory = Inventory(
        [
            _value("travel", 2000, scope=3, scope3_category=6),
            _value("missing", 500, scope=3),
            _value("goods", 1000, scope=3, scope3_category=1),
        ]
    )
    assert list(inventory.scope3_by_category_t()) == [Scope3Category(1), Scope3Category(6)]
    assert list(inventory.scope3_by_category_t().values()) == [1, 2]
    assert inventory.scope3_t() == 3.5


def test_empty_and_signed_totals_preserve_existing_quality_and_share_semantics() -> None:
    empty = Inventory(iter([]))
    assert empty.total_t() == 0
    assert empty.data_quality() is None
    assert empty.illustrative_share() == 0
    assert empty.hotspots() == []
    cancelled = Inventory(
        [
            _value("positive", 1000),
            _value("negative", -1000, factor_status="illustrative"),
        ]
    )
    assert cancelled.total_t() == 0
    assert cancelled.data_quality() is None
    assert cancelled.illustrative_share() == 0


def test_hotspots_are_stable_and_retain_existing_python_slice_semantics() -> None:
    rows = [_value(identifier, 1000) for identifier in ["z", "a", "m"]]
    inventory = Inventory(rows)
    assert inventory.hotspots() == rows
    assert inventory.hotspots(0) == []
    assert inventory.hotspots(-1) == rows[:-1]
    assert inventory.hotspots(2)[0] is rows[0]
