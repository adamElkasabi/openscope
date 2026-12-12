"""Editable accounting records retain scope, date, numeric and property contracts."""

import pytest
from pydantic import ValidationError

from openscope.accounting.domain.models import ActivityRecord, EmissionResult
from openscope.shared.reporting import Scope


def activity(**updates: object) -> ActivityRecord:
    values: dict[str, object] = {
        "activity_id": "MODEL-TEST",
        "quantity": 1,
        "unit": "kWh",
        "scope": 1,
    }
    return ActivityRecord.model_validate(values | updates)


@pytest.mark.parametrize(
    ("updates", "message"),
    [
        ({"scope": 3}, "Scope 3 requires a scope3_category"),
        ({"scope3_category": 1}, "scope3_category only valid for Scope 3"),
        ({"scope2_method": "market_based"}, "scope2_method only valid for Scope 2"),
        ({"period_start": "2025-02-01", "period_end": "2025-01-01"}, "period_end before"),
        ({"quantity": -1}, "greater than or equal to 0"),
        ({"quantity": float("inf")}, "finite number"),
        ({"scope": 3, "scope3_category": 16}, "Input should be"),
    ],
)
def test_existing_activity_validation(updates: dict[str, object], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        activity(**updates)


@pytest.mark.parametrize(
    ("updates", "expected"),
    [
        ({}, None),
        ({"period_start": "2024-01-01"}, 2024),
        ({"period_end": "2025-12-31"}, 2025),
        ({"period_start": "2024-01-01", "period_end": "2025-12-31"}, 2025),
        ({"period_end": "2025-12-31", "price_year": 2022}, 2022),
    ],
)
def test_spend_year_precedence(updates: dict[str, object], expected: int | None) -> None:
    assert activity(**updates).spend_year == expected


def test_working_activity_remains_editable_not_a_frozen_snapshot() -> None:
    value = activity(scope=3, scope3_category=1)
    assert value.scope is Scope.SCOPE_3
    value.description = "human-reviewed correction"
    value.quantity = 2
    assert value.description == "human-reviewed correction" and value.quantity == 2


def test_result_tonnes_trace_and_defaults_are_preserved() -> None:
    result = EmissionResult(
        activity_id="a",
        scope=1,
        scope3_category=None,
        scope2_method=None,
        method="average_data",
        factor_id="f",
        factor_source="source",
        factor_status="reference",
        gwp_set="AR6",
        quantity=1,
        unit="kg",
        converted_quantity=1,
        factor_unit="kg",
        gas_kg={"CO2": 1234.5},
        co2e_kg=1234.5,
        data_quality_score=3,
        trace=["original calculation"],
    )
    assert result.co2e_t == 1.2345
    assert result.energy_kwh is None and result.biogenic_co2_kg is None
    assert result.derived_from is None and result.supply_mix is None
    assert result.trace == ["original calculation"]
    invalid_updates: list[dict[str, object]] = [
        {"data_quality_score": 0},
        {"data_quality_score": 6},
        {"co2e_kg": float("nan")},
    ]
    for updates in invalid_updates:
        with pytest.raises(ValidationError):
            EmissionResult.model_validate(result.model_dump() | updates)
