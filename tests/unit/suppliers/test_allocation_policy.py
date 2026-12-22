"""Independent arithmetic/policy references using plain values, without HTTP or an ORM."""

import copy
from dataclasses import FrozenInstanceError
from datetime import date
from types import SimpleNamespace
from typing import Any

import pytest

from openscope.suppliers.domain.allocation import (
    plan_allocation,
    require_current_head,
    require_eligible_request,
    require_eligible_submission,
    stable_hash,
)
from openscope.suppliers.domain.models import AllocationFailure, AllocationFailureKind


def inputs() -> tuple[Any, Any, Any, Any, Any, Any]:
    """Build a separate plain reference, not the frozen-boundary probe fixture."""
    inventory = SimpleNamespace(reporting_year=2025, gwp_set="AR6")
    request = SimpleNamespace(
        id=3,
        supplier="Example steel",
        reporting_year=2025,
        status="accepted",
        current_submission_id=5,
    )
    body = SimpleNamespace(
        submission_id=5,
        category=1,
        allocation_share=0.1,
        allocation_basis="Ten percent annual output",
        goods_boundary="Reviewed purchased goods boundary",
        period_start=date(2025, 1, 1),
        period_end=date(2025, 12, 31),
        scope2_basis="location_based",
        include_supplier_scope3=False,
        upstream_boundary_note="Reviewed excluded upstream emissions",
        replace_activity_ids=[],
    )
    submission = SimpleNamespace(
        id=5,
        request_id=3,
        kind="submission",
        data={
            "period_basis": "explicit",
            "period_start": "2025-01-01",
            "period_end": "2025-12-31",
            "reported_gwp_set": "AR6",
            "evidence_ids": ["reference"],
            "scope1_tco2e": 100,
            "scope2_location_tco2e": 20,
            "scope2_market_tco2e": 10,
            "scope3_tco2e": 500,
        },
    )
    evidence = [SimpleNamespace(id="reference", status="clean", sha256="a" * 64)]
    return inventory, request, body, submission, evidence, []


@pytest.mark.parametrize(
    ("basis", "include_scope3", "expected"),
    [
        ("location_based", False, 12),
        ("market_based", False, 11),
        ("location_based", True, 62),
        ("market_based", True, 61),
    ],
)
def test_annual_allocation_independent_reference(
    basis: str, include_scope3: bool, expected: float
) -> None:
    inv, row, body, submission, evidence, existing = inputs()
    body.scope2_basis, body.include_supplier_scope3 = basis, include_scope3
    before = copy.deepcopy((inv, row, body, submission, evidence, existing))
    require_eligible_request(inv, row, body)
    assert require_eligible_submission(inv, row, body, submission, evidence, None) is submission
    plan = plan_allocation(inv, row, body, submission, evidence, existing)
    assert plan.allocated == expected
    assert plan.before_total == 0 and plan.after_total == expected * 1000
    assert plan.added["activity"]["quantity"] == expected
    result = plan.added["result"]
    assert result["co2e_kg"] == expected * 1000
    assert result["data_quality_score"] == 3
    assert result["method"] == "estimated" and result["gas_kg"] == {}
    assert result["gwp_set"] == "AR6" and result["scope3_category"] == 1
    assert "not a product footprint" in result["trace"][0]
    assert "Evidence SHA256: " + "a" * 64 in result["trace"]
    assert (inv, row, body, submission, evidence, existing) == before
    with pytest.raises(FrozenInstanceError):
        plan.__setattr__("allocated", 99)


def test_replacement_delta_keeps_tonnes_and_kilograms_distinct() -> None:
    inv, row, body, submission, evidence, existing = inputs()
    prior = plan_allocation(inv, row, body, submission, evidence, existing).added
    prior["activity"]["activity_id"] = prior["result"]["activity_id"] = "prior-estimate"
    prior["activity"]["supplier"] = "  EXAMPLE STEEL "
    prior["result"]["co2e_kg"] = 50
    body.replace_activity_ids = ["prior-estimate"]
    existing = [prior]
    before = copy.deepcopy(existing)
    plan = plan_allocation(inv, row, body, submission, evidence, existing)
    assert plan.removed == existing
    assert plan.before_total == 50 and plan.after_total == 12000
    assert (plan.after_total - plan.before_total) / 1000 == 11.95
    assert existing == before


@pytest.mark.parametrize("scope3", [None, 0])
def test_null_is_not_silently_treated_as_reported_zero(scope3: float | None) -> None:
    inv, row, body, submission, evidence, existing = inputs()
    body.include_supplier_scope3 = True
    submission.data["scope3_tco2e"] = scope3
    if scope3 is None:
        with pytest.raises(
            AllocationFailure, match="Supplier Scope 3 is missing, not zero"
        ) as error:
            plan_allocation(inv, row, body, submission, evidence, existing)
        assert error.value.kind is AllocationFailureKind.INVALID
    else:
        assert plan_allocation(inv, row, body, submission, evidence, existing).allocated == 12


@pytest.mark.parametrize("kind", ["period", "gwp", "evidence", "active"])
def test_native_submission_rejections_remain_categorized_without_http(kind: str) -> None:
    inv, row, body, submission, evidence, _ = inputs()
    state = None
    if kind == "period":
        body.period_end = date(2025, 6, 30)
    elif kind == "gwp":
        submission.data["reported_gwp_set"] = "AR5"
    elif kind == "evidence":
        evidence[0].status = "quarantined"
    else:
        state = SimpleNamespace(allocations={"3": {}})
    with pytest.raises(AllocationFailure) as error:
        require_eligible_submission(inv, row, body, submission, evidence, state)
    assert error.value.kind is (
        AllocationFailureKind.CONFLICT if kind == "active" else AllocationFailureKind.INVALID
    )


def test_native_request_and_lineage_decisions() -> None:
    inv, row, body, _, _, _ = inputs()
    require_current_head(11, 11)
    with pytest.raises(AllocationFailure, match="current lineage head is 12") as error:
        require_current_head(11, 12)
    assert error.value.kind is AllocationFailureKind.CONFLICT
    inv.reporting_year = 2024
    row.status = "submitted"
    with pytest.raises(AllocationFailure, match="reporting years must match") as error:
        require_eligible_request(inv, row, body)
    assert error.value.kind is AllocationFailureKind.INVALID


def test_native_hash_preserves_mapping_order_independence_and_sequence_order() -> None:
    assert stable_hash({"b": 2, "a": 1}) == stable_hash({"a": 1, "b": 2})
    assert stable_hash(["a", "b"]) != stable_hash(["b", "a"])
    assert stable_hash(0) != stable_hash(0.0)
