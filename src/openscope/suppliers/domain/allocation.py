"""Existing annual supplier allocation rules/math/trace; no implicit rebasing or prorating."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from datetime import date
from typing import Any

from openscope.accounting.domain.models import ActivityRecord, EmissionResult
from openscope.suppliers.domain.models import (
    AllocationFailure,
    AllocationFailureKind,
    AllocationPlan,
)
from openscope.suppliers.domain.ports import (
    AllocationInput,
    AllocationState,
    Evidence,
    InventoryBasis,
    Submission,
    SupplierRequest,
)


def stable_hash(value: object) -> str:
    """Retain canonical JSON hashing used by existing preview-token payloads."""
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def require_current_head(inventory_id: int, head_id: int) -> None:
    """Reject a stale lineage without changing how the caller resolves or locks it."""
    if head_id != inventory_id:
        raise AllocationFailure(
            AllocationFailureKind.CONFLICT,
            f"Stale inventory snapshot; current lineage head is {head_id}",
        )


def require_eligible_request(
    inv: InventoryBasis, row: SupplierRequest, body: AllocationInput
) -> None:
    """Check year and current acceptance before the caller loads a submission."""
    if inv.reporting_year != row.reporting_year:
        raise AllocationFailure(
            AllocationFailureKind.INVALID, "Supplier and inventory reporting years must match"
        )
    if row.status != "accepted" or row.current_submission_id != body.submission_id:
        raise AllocationFailure(
            AllocationFailureKind.CONFLICT, "A current accepted submission is required"
        )


def require_eligible_submission(
    inv: InventoryBasis,
    row: SupplierRequest,
    body: AllocationInput,
    submission: Submission | None,
    evidence: Sequence[Evidence],
    state: AllocationState | None,
) -> Submission:
    """Check the submission/boundaries/evidence before loading inventory line snapshots."""
    if not submission or submission.request_id != row.id or submission.kind != "submission":
        raise AllocationFailure(AllocationFailureKind.MISSING, "Submission unavailable")
    data = submission.data
    if data.get("period_basis") != "explicit":
        raise AllocationFailure(
            AllocationFailureKind.INVALID,
            "Legacy submissions need explicit annual period and evidence before incorporation",
        )
    start, end = date(row.reporting_year, 1, 1), date(row.reporting_year, 12, 31)
    if (
        body.period_start != start
        or body.period_end != end
        or (
            data.get("period_start") != start.isoformat()
            or data.get("period_end") != end.isoformat()
        )
    ):
        raise AllocationFailure(
            AllocationFailureKind.INVALID,
            "Only matching full-calendar-year allocation supported; no implicit prorating",
        )
    if data.get("reported_gwp_set") != inv.gwp_set:
        raise AllocationFailure(
            AllocationFailureKind.INVALID,
            "Supplier and inventory GWP bases must match; aggregate CO2e cannot be rebased",
        )
    ids = data.get("evidence_ids", [])
    if not ids or {e.id for e in evidence if e.status == "clean"} != set(ids):
        raise AllocationFailure(
            AllocationFailureKind.INVALID,
            "At least one scanned-clean attached document is required",
        )
    if state and str(row.id) in state.allocations:
        raise AllocationFailure(
            AllocationFailureKind.CONFLICT,
            "Supplier request already incorporated; reverse it before reallocating",
        )
    if len(set(body.replace_activity_ids)) != len(body.replace_activity_ids):
        raise AllocationFailure(
            AllocationFailureKind.INVALID, "Replacement activity IDs must be unique"
        )
    return submission


def plan_allocation(
    inv: InventoryBasis,
    row: SupplierRequest,
    body: AllocationInput,
    submission: Submission,
    evidence: Sequence[Evidence],
    existing: list[dict[str, Any]],
) -> AllocationPlan:
    """Compute existing replacements, allocation arithmetic and exact evidence trace."""
    data = submission.data
    by_id = {line["activity"]["activity_id"]: line for line in existing}
    if len(by_id) != len(existing):
        raise AllocationFailure(
            AllocationFailureKind.CONFLICT,
            "Inventory has duplicate activity IDs; reconcile before incorporation",
        )
    removed = []
    for activity_id in body.replace_activity_ids:
        old = by_id.get(activity_id)
        if old is None:
            raise AllocationFailure(
                AllocationFailureKind.INVALID, "Replacement line does not exist"
            )
        a = old["activity"]
        if (
            a["scope"] != 3
            or a.get("scope3_category") != body.category
            or (a.get("supplier") or "").strip().casefold() != row.supplier.strip().casefold()
        ):
            raise AllocationFailure(
                AllocationFailureKind.INVALID,
                "Replace only this supplier's matching Scope 3 category lines",
            )
        if activity_id.startswith("supplier-request-"):
            raise AllocationFailure(
                AllocationFailureKind.CONFLICT,
                "An incorporated line must be reversed, not replaced",
            )
        removed.append(old)
    scope2 = (
        data["scope2_location_tco2e"]
        if body.scope2_basis == "location_based"
        else data.get("scope2_market_tco2e")
    )
    if scope2 is None:
        raise AllocationFailure(
            AllocationFailureKind.INVALID, "Selected Scope 2 basis was not supplied"
        )
    if body.include_supplier_scope3 and data.get("scope3_tco2e") is None:
        raise AllocationFailure(
            AllocationFailureKind.INVALID, "Supplier Scope 3 is missing, not zero"
        )
    annual = (
        data["scope1_tco2e"]
        + scope2
        + (data.get("scope3_tco2e", 0) or 0 if body.include_supplier_scope3 else 0)
    )
    allocated = annual * body.allocation_share
    activity_id = f"supplier-request-{row.id}-submission-{submission.id}"
    activity = ActivityRecord(
        activity_id=activity_id,
        description=f"Allocated annual supplier emissions: {row.supplier}",
        quantity=allocated,
        unit="t",
        scope=3,
        scope3_category=body.category,
        method="estimated",
        supplier=row.supplier,
        period_start=body.period_start,
        period_end=body.period_end,
    )
    scope3_label = (
        " + supplier Scope 3" if body.include_supplier_scope3 else " (supplier Scope 3 excluded)"
    )
    trace = [
        "Company-level allocated estimate, not a product footprint or complete hybrid calculation",
        f"Reported supplier GWP basis: {data['reported_gwp_set']}; no aggregate rebasing",
        f"Accepted supplier submission {submission.id}; supplier request {row.id}",
        f"Annual supplier Scope 1 + {body.scope2_basis} Scope 2"
        f"{scope3_label}"
        f" = {annual:.12g} tCO2e",
        f"Customer allocation: {annual:.12g} × {body.allocation_share:.12g} "
        f"= {allocated:.12g} tCO2e",
        f"Allocation evidence: {body.allocation_basis}",
        f"Goods/operational boundary: {body.goods_boundary}",
        f"Upstream boundary: {body.upstream_boundary_note}",
        "Evidence SHA256: " + ", ".join(e.sha256 for e in evidence),
        "Supplier assurance is self-reported; "
        "quality is conservatively 3, not automatically upgraded",
    ]
    result = EmissionResult(
        activity_id=activity_id,
        scope=3,
        scope3_category=body.category,
        scope2_method=None,
        method="estimated",
        factor_id=f"SUPPLIER-SUBMISSION-{submission.id}",
        factor_source=f"Reviewed supplier submission {submission.id}",
        factor_status="custom",
        gwp_set=inv.gwp_set,
        quantity=allocated,
        unit="t",
        converted_quantity=allocated,
        factor_unit="t",
        gas_kg={},
        co2e_kg=allocated * 1000,
        data_quality_score=3,
        trace=trace,
    )
    retained = [
        line
        for line in existing
        if line["activity"]["activity_id"] not in body.replace_activity_ids
    ]
    if activity_id in by_id:
        raise AllocationFailure(AllocationFailureKind.CONFLICT, "Incorporation line already exists")
    added = {"activity": activity.model_dump(mode="json"), "result": result.model_dump(mode="json")}
    after = retained + [added]
    before_total = sum(EmissionResult.model_validate(line["result"]).co2e_kg for line in existing)
    after_total = sum(EmissionResult.model_validate(line["result"]).co2e_kg for line in after)
    return AllocationPlan(allocated, added, removed, after, before_total, after_total)
