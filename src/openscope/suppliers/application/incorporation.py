"""Existing supplier incorporation workflows; caller-scoped transactions and explicit effects."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

from openscope.suppliers.application import commands
from openscope.suppliers.application.models import (
    SupplierContext,
    SupplierFailure,
    SupplierFailureKind,
)
from openscope.suppliers.application.ports import Evidence, SupplierRequest


def incorporation_evidence(deps: SupplierContext, row: SupplierRequest) -> Sequence[Evidence]:
    """Run the existing incorporation evidence use case without implicit transaction effects."""
    return deps.store.attached(row, (row.submission or {}).get("evidence_ids", []))


def preview(deps: SupplierContext, request_id: int, body: commands.Allocation) -> dict[str, Any]:
    """Run the existing preview use case without implicit transaction effects."""
    row = deps.store.owned(request_id)
    prepared = deps.store.prepare(row, body, incorporation_evidence(deps, row))
    return {k: v for k, v in prepared.items() if k not in {"after", "removed"}}


def apply(
    deps: SupplierContext,
    request_id: int,
    body: commands.Allocation,
    preview_token: str,
    actor: Callable[[], str],
) -> dict[str, Any]:
    """Run the existing incorporate use case without implicit transaction effects."""
    row = deps.store.owned(request_id)
    allocation = body
    prepared = deps.store.prepare(row, allocation, incorporation_evidence(deps, row))
    if not deps.entropy.compare_digest(preview_token, prepared["preview_token"]):
        raise SupplierFailure(
            SupplierFailureKind.CONFLICT, "Preview is stale or inputs changed; preview again"
        )
    parent = deps.store.inventory(body.inventory_id)
    root, state = deps.store.lineage(parent.id)
    if state is None:
        state = deps.store.add_state(root_id=root, head_id=parent.id, allocations={})
    new = deps.store.save_snapshot(
        parent, prepared["after"], name=f"{parent.name} + {row.supplier}"
    )
    record = deps.store.event(
        row,
        "inventory.incorporated",
        actor(),
        {
            "input": dict(allocation.payload),
            "source_inventory_id": parent.id,
            "result_inventory_id": new.id,
            "allocated_tco2e": prepared["allocated_tco2e"],
            "removed": prepared["removed"],
            "added": prepared["added"],
            "preview_token": preview_token,
        },
    )
    state.allocations = {
        **state.allocations,
        str(row.id): {
            "event_id": record.id,
            "activity_id": prepared["added"]["activity"]["activity_id"],
            "removed": prepared["removed"],
        },
    }
    state.head_id = new.id
    deps.store.add_link(inventory_id=new.id, root_id=root, parent_id=parent.id, event_id=record.id)
    deps.store.commit()
    return {
        "inventory_id": new.id,
        "incorporation_event_id": record.id,
        "root_inventory_id": root,
        "allocated_tco2e": prepared["allocated_tco2e"],
    }


def reverse(
    deps: SupplierContext, request_id: int, body: commands.Reverse, actor: Callable[[], str]
) -> dict[str, Any]:
    """Run the existing reverse use case without implicit transaction effects."""
    row = deps.store.owned(request_id)
    parent = deps.store.inventory(body.inventory_id)
    root, state = deps.store.lineage(parent.id)
    active = state.allocations.get(str(row.id)) if state else None
    if not active or active["event_id"] != body.incorporation_event_id:
        raise SupplierFailure(
            SupplierFailureKind.CONFLICT, "No matching active incorporation to reverse"
        )
    current = deps.store.snapshots(parent)
    ids = {line["activity"]["activity_id"] for line in current}
    if active["activity_id"] not in ids or any(
        line["activity"]["activity_id"] in ids for line in active["removed"]
    ):
        raise SupplierFailure(
            SupplierFailureKind.CONFLICT,
            "Inventory cannot be safely reversed; reconcile the lineage",
        )
    restored = [
        line for line in current if line["activity"]["activity_id"] != active["activity_id"]
    ] + active["removed"]
    new = deps.store.save_snapshot(parent, restored, name=f"{parent.name} (reversed)")
    record = deps.store.event(
        row,
        "inventory.reversed",
        actor(),
        {
            "incorporation_event_id": body.incorporation_event_id,
            "reason": body.reason,
            "source_inventory_id": parent.id,
            "result_inventory_id": new.id,
        },
    )
    assert state is not None
    state.allocations = {k: v for k, v in state.allocations.items() if k != str(row.id)}
    state.head_id = new.id
    deps.store.add_link(inventory_id=new.id, root_id=root, parent_id=parent.id, event_id=record.id)
    deps.store.commit()
    return {"inventory_id": new.id, "reversal_event_id": record.id, "root_inventory_id": root}
