"""Explicit reviewed supplier allocation into copy-on-write inventory snapshots.

Preview -> approval token -> new inventory, never a silent edit of an existing inventory.
One active allocation per supplier request / inventory lineage; reversal is also a snapshot.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from openscope.accounting.domain.calculator import BatchResult
from openscope.accounting.domain.inventory import Inventory
from openscope.accounting.domain.models import EmissionResult
from openscope.api import db
from openscope.api.service import Service
from openscope.api.supplier_errors import allocation_errors
from openscope.infrastructure.persistence.sqlalchemy import suppliers as repository
from openscope.interfaces.api.schemas.supplier_allocation import Allocation as Allocation
from openscope.interfaces.api.schemas.supplier_allocation import Apply as Apply
from openscope.interfaces.api.schemas.supplier_allocation import Reverse as Reverse
from openscope.interfaces.api.schemas.supplier_allocation import Text as Text
from openscope.suppliers.domain.allocation import (
    plan_allocation,
    require_current_head,
    require_eligible_request,
    require_eligible_submission,
)
from openscope.suppliers.domain.allocation import stable_hash as _stable_hash


def stable_hash(value: Any) -> str:
    """Retain the historical signature/import/pickle entry while delegating hashing."""
    return _stable_hash(value)


def snapshots(inv: db.Inventory) -> list[dict[str, Any]]:
    """Retain the historical copy boundary, delegated to native persistence."""
    return repository.snapshots(inv)


def lineage(session: Session, inventory_id: int) -> tuple[int, db.SupplierInventoryState | None]:
    root, state = repository.lineage_state(session, inventory_id)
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
        submission = repository.submission(session, body.submission_id)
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
    return repository.stage_snapshot(
        session, parent, lines, analytics.model_dump(mode="json"), name=name
    )
