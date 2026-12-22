"""Supplier workflow adapter: projections, eligibility and copy-on-write staging."""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from datetime import date
from types import SimpleNamespace
from typing import Any, cast

from sqlalchemy.orm import Session

from openscope.accounting.domain.calculator import BatchResult
from openscope.accounting.domain.inventory import Inventory
from openscope.accounting.domain.models import EmissionResult
from openscope.infrastructure.persistence.sqlalchemy import models as db
from openscope.infrastructure.persistence.sqlalchemy import suppliers as repository
from openscope.suppliers.application import commands, ports
from openscope.suppliers.application.models import SupplierFailure, SupplierFailureKind
from openscope.suppliers.domain.allocation import (
    plan_allocation,
    require_current_head,
    require_eligible_request,
    require_eligible_submission,
    stable_hash,
)
from openscope.suppliers.domain.models import AllocationFailure, AllocationFailureKind
from openscope.suppliers.domain.ports import AllocationInput

InventoryLookup = Callable[[Session, int], db.Inventory]
Analytics = Callable[[Inventory, BatchResult], dict[str, Any]]


@contextmanager
def allocation_failures() -> Iterator[None]:
    """Translate policy categories to application failures without HTTP round trips."""
    try:
        yield
    except AllocationFailure as error:
        kind = {
            AllocationFailureKind.INVALID: SupplierFailureKind.INVALID,
            AllocationFailureKind.MISSING: SupplierFailureKind.MISSING,
            AllocationFailureKind.CONFLICT: SupplierFailureKind.CONFLICT,
        }[error.kind]
        raise SupplierFailure(kind, error.detail) from None


def event(
    session: Session, row: db.SupplierRequest, kind: str, actor: str, data: dict[str, Any]
) -> db.SupplierEvent:
    """Keep the live compatibility seam over native event/version persistence."""
    return repository.event(session, row, kind, actor, data)


def delivery_status(session: Session, row: db.SupplierRequest) -> str:
    """Run the existing delivery status boundary with explicit native dependencies."""
    if row.delivery_mail_id is None:
        return "manual"
    mail = cast(
        db.MailOutbox | None, repository.SupplierRepository(session).mail(row.delivery_mail_id)
    )
    if not mail:
        return "unavailable"
    if mail.delivered_at:
        return "delivered"
    if mail.expires_at <= time.time():
        return "expired_or_cancelled"
    if mail.attempts >= 5:
        return "failed"
    return "retrying" if mail.attempts else "queued"


def supplier_out(session: Session, row: db.SupplierRequest) -> dict[str, Any]:
    """Run the existing supplier out boundary with explicit native dependencies."""
    return {
        "id": row.id,
        "supplier": row.supplier,
        "email": row.email,
        "reporting_year": row.reporting_year,
        "status": row.status,
        "expires_at": row.expires_at,
        "submission": row.submission,
        "review": row.review,
        "version": row.version,
        "current_submission_id": row.current_submission_id,
        "delivery_status": delivery_status(session, row),
    }


def owned(session: Session, request_id: int) -> db.SupplierRequest:
    """Run the existing owned boundary with explicit native dependencies."""
    row = repository.request(session, request_id)
    if row is None:
        raise SupplierFailure(SupplierFailureKind.MISSING, "Supplier request not found")
    return row


def attached(
    session: Session, row: db.SupplierRequest, ids: list[str]
) -> list[db.SupplierEvidence]:
    """Run the existing attached boundary with explicit native dependencies."""
    files = repository.attached_files(session, row.id, ids)
    if len(files) != len(ids):
        raise SupplierFailure(SupplierFailureKind.MISSING, "Evidence unavailable")
    return sorted(files, key=lambda f: f.id)


def editable(row: db.SupplierRequest) -> None:
    """Run the existing editable boundary with explicit native dependencies."""
    if row.status not in {"invited", "changes_requested"}:
        raise SupplierFailure(
            SupplierFailureKind.CONFLICT, "Submission is locked pending review or already accepted"
        )


def evidence_out(row: db.SupplierEvidence) -> dict[str, Any]:
    """Run the existing evidence out boundary with explicit native dependencies."""
    return {
        "id": row.id,
        "filename": row.filename,
        "media_type": row.media_type,
        "size_bytes": row.size_bytes,
        "sha256": row.sha256,
        "status": row.status,
        "scan_result": row.scan_result,
        "created_at": row.created_at.isoformat(),
    }


def snapshots(inv: db.Inventory) -> list[dict[str, Any]]:
    """Retain the historical copy boundary, delegated to native persistence."""
    return repository.snapshots(inv)


def lineage(session: Session, inventory_id: int) -> tuple[int, db.SupplierInventoryState | None]:
    """Run the existing lineage boundary with explicit native dependencies."""
    root, state = repository.lineage_state(session, inventory_id)
    if state:
        with allocation_failures():
            require_current_head(inventory_id, state.head_id)
    return root, state


def prepare(
    session: Session,
    row: db.SupplierRequest,
    body: AllocationInput,
    lookup: InventoryLookup,
    evidence: list[db.SupplierEvidence],
    *,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Keep ORM reads, snapshot copying, token binding and HTTP mapping at their old seam."""
    inv = lookup(session, body.inventory_id)
    root, state = lineage(session, inv.id)
    with allocation_failures():
        require_eligible_request(inv, row, body)
        submission = repository.submission(session, body.submission_id)
        eligible = require_eligible_submission(inv, row, body, submission, evidence, state)
        existing = snapshots(inv)
        plan = plan_allocation(inv, row, body, eligible, evidence, existing)
        token = stable_hash(
            {
                "input": payload,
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
    analytics_for: Analytics,
    *,
    name: str,
) -> db.Inventory:
    """Run the existing save snapshot boundary with explicit native dependencies."""
    results = [EmissionResult.model_validate(line["result"]) for line in lines]
    analytics = analytics_for(Inventory(results), BatchResult(results=results, errors=[]))
    return repository.stage_snapshot(session, parent, lines, analytics, name=name)


class SupplierStore(repository.SupplierRepository):
    """Workflow operations with explicit inventory effects and no implicit commits."""

    def __init__(self, session: Session, lookup: InventoryLookup, analytics: Analytics) -> None:
        """Borrow one tenant-bound transaction and explicit inventory effects."""
        super().__init__(session)
        self.lookup, self.analytics = lookup, analytics

    def owned(self, request_id: int) -> ports.SupplierRequest:
        """Resolve the tenant-visible request with the original missing diagnostic."""
        return owned(self.session, request_id)

    def editable(self, row: ports.SupplierRequest) -> None:
        """Retain the shared editability fence."""
        editable(cast(db.SupplierRequest, row))

    def project(self, row: ports.SupplierRequest) -> dict[str, Any]:
        """Project at the original post-commit/refresh point."""
        return supplier_out(self.session, cast(db.SupplierRequest, row))

    def attached(self, row: ports.SupplierRequest, ids: list[str]) -> Sequence[ports.Evidence]:
        """Check ownership/missing files and retain ID ordering."""
        return attached(self.session, cast(db.SupplierRequest, row), ids)

    def evidence_out(self, file: ports.Evidence) -> dict[str, Any]:
        """Project unchanged evidence metadata without loading bytes."""
        return evidence_out(cast(db.SupplierEvidence, file))

    def event(
        self, row: ports.SupplierRequest, kind: str, actor: str, data: dict[str, Any]
    ) -> ports.Event:
        """Stage event, version increment and flush in the accepted order."""
        return event(self.session, cast(db.SupplierRequest, row), kind, actor, data)

    def inventory(self, inventory_id: int) -> ports.Inventory:
        """Resolve the same borrowed-session inventory effect."""
        return self.lookup(self.session, inventory_id)

    def lineage(self, inventory_id: int) -> tuple[int, ports.AllocationState | None]:
        """Retain current-head and versioned lineage behavior."""
        return lineage(self.session, inventory_id)

    def prepare(
        self,
        row: ports.SupplierRequest,
        body: commands.Allocation,
        evidence: Sequence[ports.Evidence],
    ) -> dict[str, Any]:
        """Use already validated caller values; preserve original JSON token payload exactly."""
        values = dict(body.payload)
        for name in ("period_start", "period_end"):
            if isinstance(values[name], str):
                values[name] = date.fromisoformat(values[name])
        return prepare(
            self.session,
            cast(db.SupplierRequest, row),
            cast(AllocationInput, SimpleNamespace(**values)),
            self.lookup,
            cast(list[db.SupplierEvidence], evidence),
            payload=body.payload,
        )

    def snapshots(self, parent: ports.Inventory) -> list[dict[str, Any]]:
        """Retain deep-copy and line-load points."""
        return snapshots(cast(db.Inventory, parent))

    def save_snapshot(
        self, parent: ports.Inventory, lines: list[dict[str, Any]], *, name: str
    ) -> ports.Inventory:
        """Stage original analytics, errors and lines with the existing explicit flush."""
        return save_snapshot(
            self.session, cast(db.Inventory, parent), lines, self.analytics, name=name
        )


class SupplierEvidenceStore(SupplierStore, repository.SupplierEvidenceRepository):
    """Evidence operations on the same caller-owned workflow transaction."""

    def mutable_attached(
        self, row: ports.SupplierRequest, ids: list[str]
    ) -> list[db.SupplierEvidence]:
        """Retain live attachment eligibility and deterministic ordering."""
        return attached(self.session, cast(db.SupplierRequest, row), ids)
