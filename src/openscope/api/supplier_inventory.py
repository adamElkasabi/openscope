"""Explicit reviewed supplier allocation into copy-on-write inventory snapshots.

Preview -> approval token -> new inventory, never a silent edit of an existing inventory.
One active allocation per supplier request / inventory lineage; reversal is also a snapshot.
"""

from __future__ import annotations

import copy
from datetime import date
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy.orm import Session

from openscope.accounting.domain.calculator import BatchResult
from openscope.accounting.domain.inventory import Inventory
from openscope.accounting.domain.models import EmissionResult
from openscope.api import db
from openscope.api.service import Service
from openscope.api.supplier_errors import allocation_errors
from openscope.suppliers.domain.allocation import (
    plan_allocation,
    require_current_head,
    require_eligible_request,
    require_eligible_submission,
)
from openscope.suppliers.domain.allocation import stable_hash as _stable_hash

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
    """Retain the historical signature/import/pickle entry while delegating hashing."""
    return _stable_hash(value)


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
    if state:
        with allocation_errors():
            require_current_head(inventory_id, state.head_id)
    return root, state


def prepare(
    session: Session,
    row: db.SupplierRequest,
    body: Allocation,
    service: Service,
    evidence: list[db.SupplierEvidence],
) -> dict[str, Any]:
    """Keep ORM reads, snapshot copying, token binding and HTTP mapping at their old seam."""
    inv = service.get_inventory(session, body.inventory_id)
    root, state = lineage(session, inv.id)
    with allocation_errors():
        require_eligible_request(inv, row, body)
        submission = session.get(db.SupplierEvent, body.submission_id)
        eligible = require_eligible_submission(inv, row, body, submission, evidence, state)
        existing = snapshots(inv)
        plan = plan_allocation(inv, row, body, eligible, evidence, existing)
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
            "allocated_tco2e": plan.allocated,
            "removed_tco2e": sum(line["result"]["co2e_kg"] for line in plan.removed) / 1000,
            "delta_tco2e": (plan.after_total - plan.before_total) / 1000,
            "added": plan.added,
            "removed": plan.removed,
            "after": plan.after,
            "warnings": [
                "Preview does not modify an inventory. Apply creates a new snapshot.",
                "Company-level allocation is not a product footprint; "
                "review completeness and double counting.",
                "Appending without replacements may double count existing "
                "spend/activity estimates.",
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
