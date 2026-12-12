"""Explicit reviewed supplier allocation into copy-on-write inventory snapshots.

Preview -> approval token -> new inventory, never a silent edit of an existing inventory.
One active allocation per supplier request / inventory lineage; reversal is also a snapshot.
"""

from __future__ import annotations

import copy
import hashlib
import json
from datetime import date
from typing import Annotated, Any, Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy.orm import Session

from openscope.accounting.domain.calculator import BatchResult
from openscope.accounting.domain.inventory import Inventory
from openscope.accounting.domain.models import ActivityRecord, EmissionResult
from openscope.api import db
from openscope.api.service import Service

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=2000)]


class Allocation(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    inventory_id: int = Field(gt=0)
    submission_id: int = Field(gt=0)
    category: Literal[1, 2]
    allocation_share: float = Field(gt=0, le=1)
    allocation_basis: Text
    goods_boundary: Text
    period_start: date
    period_end: date
    scope2_basis: Literal["location_based", "market_based"]
    include_supplier_scope3: bool = False
    upstream_boundary_note: Text
    replace_activity_ids: list[str] = Field(default_factory=list, max_length=10000)
    approval_note: Text


class Apply(Allocation):
    preview_token: str = Field(pattern=r"^[a-f0-9]{64}$")


class Reverse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    inventory_id: int = Field(gt=0)
    incorporation_event_id: int = Field(gt=0)
    reason: Text


def stable_hash(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def snapshots(inv: db.Inventory) -> list[dict[str, Any]]:
    return [
        {"activity": copy.deepcopy(line.activity), "result": copy.deepcopy(line.result)}
        for line in inv.lines
    ]


def lineage(session: Session, inventory_id: int) -> tuple[int, db.SupplierInventoryState | None]:
    link = session.get(db.SupplierInventoryLink, inventory_id)
    root = link.root_id if link else inventory_id
    tenant = session.info.get("tenant_id", "legacy")
    state = session.get(db.SupplierInventoryState, (tenant, root))
    if state and state.head_id != inventory_id:
        raise HTTPException(
            409, f"Stale inventory snapshot; current lineage head is {state.head_id}"
        )
    return root, state


def prepare(
    session: Session,
    row: db.SupplierRequest,
    body: Allocation,
    service: Service,
    evidence: list[db.SupplierEvidence],
) -> dict[str, Any]:
    inv = service.get_inventory(session, body.inventory_id)
    root, state = lineage(session, inv.id)
    if inv.reporting_year != row.reporting_year:
        raise HTTPException(422, "Supplier and inventory reporting years must match")
    if row.status != "accepted" or row.current_submission_id != body.submission_id:
        raise HTTPException(409, "A current accepted submission is required")
    submission = session.get(db.SupplierEvent, body.submission_id)
    if not submission or submission.request_id != row.id or submission.kind != "submission":
        raise HTTPException(404, "Submission unavailable")
    data = submission.data
    if data.get("period_basis") != "explicit":
        raise HTTPException(
            422, "Legacy submissions need explicit annual period and evidence before incorporation"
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
        raise HTTPException(
            422, "Only matching full-calendar-year allocation supported; no implicit prorating"
        )
    if data.get("reported_gwp_set") != inv.gwp_set:
        raise HTTPException(
            422, "Supplier and inventory GWP bases must match; aggregate CO2e cannot be rebased"
        )
    ids = data.get("evidence_ids", [])
    if not ids or {e.id for e in evidence if e.status == "clean"} != set(ids):
        raise HTTPException(422, "At least one scanned-clean attached document is required")
    if state and str(row.id) in state.allocations:
        raise HTTPException(
            409, "Supplier request already incorporated; reverse it before reallocating"
        )
    if len(set(body.replace_activity_ids)) != len(body.replace_activity_ids):
        raise HTTPException(422, "Replacement activity IDs must be unique")
    existing = snapshots(inv)
    by_id = {line["activity"]["activity_id"]: line for line in existing}
    if len(by_id) != len(existing):
        raise HTTPException(
            409, "Inventory has duplicate activity IDs; reconcile before incorporation"
        )
    removed = []
    for activity_id in body.replace_activity_ids:
        old = by_id.get(activity_id)
        if old is None:
            raise HTTPException(422, "Replacement line does not exist")
        a = old["activity"]
        if (
            a["scope"] != 3
            or a.get("scope3_category") != body.category
            or (a.get("supplier") or "").strip().casefold() != row.supplier.strip().casefold()
        ):
            raise HTTPException(422, "Replace only this supplier's matching Scope 3 category lines")
        if activity_id.startswith("supplier-request-"):
            raise HTTPException(409, "An incorporated line must be reversed, not replaced")
        removed.append(old)
    scope2 = (
        data["scope2_location_tco2e"]
        if body.scope2_basis == "location_based"
        else data.get("scope2_market_tco2e")
    )
    if scope2 is None:
        raise HTTPException(422, "Selected Scope 2 basis was not supplied")
    if body.include_supplier_scope3 and data.get("scope3_tco2e") is None:
        raise HTTPException(422, "Supplier Scope 3 is missing, not zero")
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
        raise HTTPException(409, "Incorporation line already exists")
    added = {"activity": activity.model_dump(mode="json"), "result": result.model_dump(mode="json")}
    after = retained + [added]
    before_total = sum(EmissionResult.model_validate(line["result"]).co2e_kg for line in existing)
    after_total = sum(EmissionResult.model_validate(line["result"]).co2e_kg for line in after)
    token = stable_hash(
        {
            "input": body.model_dump(mode="json"),
            "inventory": existing,
            "request_version": row.version,
            "state_version": state.version if state else None,
            "evidence": [(e.id, e.sha256, e.version) for e in evidence],
        }
    )
    return {
        "preview_token": token,
        "root_id": root,
        "allocated_tco2e": allocated,
        "removed_tco2e": sum(line["result"]["co2e_kg"] for line in removed) / 1000,
        "delta_tco2e": (after_total - before_total) / 1000,
        "added": added,
        "removed": removed,
        "after": after,
        "warnings": [
            "Preview does not modify an inventory. Apply creates a new snapshot.",
            "Company-level allocation is not a product footprint; "
            "review completeness and double counting.",
            "Appending without replacements may double count existing spend/activity estimates.",
        ],
    }


def save_snapshot(
    session: Session,
    parent: db.Inventory,
    lines: list[dict[str, Any]],
    service: Service,
    *,
    name: str,
) -> db.Inventory:
    results = [EmissionResult.model_validate(line["result"]) for line in lines]
    analytics = service.analytics(Inventory(results), BatchResult(results=results, errors=[]))
    row = db.Inventory(
        name=name[:200],
        source="supplier",
        gwp_set=parent.gwp_set,
        reporting_year=parent.reporting_year,
        summary=analytics.model_dump(mode="json"),
        errors=[],
    )
    # Preserve prior error evidence: incorporating a supplier does not cure unrelated errors.
    row.errors = copy.deepcopy(parent.errors)
    summary = copy.deepcopy(row.summary)
    summary["errors"] = copy.deepcopy(parent.summary.get("errors", []))
    row.summary = summary
    for line in lines:
        r = line["result"]
        row.lines.append(
            db.ResultLine(
                activity_id=r["activity_id"],
                scope=r["scope"],
                co2e_kg=r["co2e_kg"],
                activity=copy.deepcopy(line["activity"]),
                result=copy.deepcopy(r),
            )
        )
    session.add(row)
    session.flush()
    return row
