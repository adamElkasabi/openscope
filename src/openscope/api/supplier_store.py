"""Temporary borrowed-session supplier bridge; canonical persistence is Step 11.

No automatic commit, flush, rollback or session close is introduced. The interface
passes its live legacy module so existing helper/patch seams resolve at call time.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from types import ModuleType
from typing import Any, cast

from sqlalchemy import select
from sqlalchemy.orm import Session

from openscope.api import db
from openscope.api.service import Service
from openscope.api.supplier_errors import supplier_errors_from_legacy
from openscope.api.supplier_inventory import Allocation
from openscope.suppliers.application import commands, ports


class SupplierStore:
    """Expose consumed operations over the exact caller's tenant-bound session."""

    def __init__(self, session: Session, service: Service, legacy: ModuleType) -> None:
        """Retain live transaction/service/helpers, not a detached data copy."""
        self.session, self.service, self.legacy = session, service, legacy

    def owned(self, request_id: int) -> ports.SupplierRequest:
        """Retain the legacy tenant-visible primary-key lookup and diagnostics."""
        with supplier_errors_from_legacy():
            return cast(db.SupplierRequest, self.legacy.owned(self.session, request_id))

    def editable(self, row: ports.SupplierRequest) -> None:
        """Retain the existing editability check shared with evidence workflows."""
        with supplier_errors_from_legacy():
            self.legacy.editable(row)

    def requests(self) -> Iterable[ports.SupplierRequest]:
        """Keep descending request iteration without eager projection or a new query."""
        return self.session.scalars(
            select(db.SupplierRequest).order_by(db.SupplierRequest.id.desc())
        )

    def history(self, request_id: int) -> list[dict[str, Any]]:
        """Retain the exact ordered append-only event projection."""
        return [
            {
                "id": e.id,
                "kind": e.kind,
                "actor": e.actor,
                "occurred_at": e.occurred_at.isoformat(),
                "data": e.data,
            }
            for e in self.session.scalars(
                select(db.SupplierEvent)
                .where(db.SupplierEvent.request_id == request_id)
                .order_by(db.SupplierEvent.id)
            )
        ]

    def project(self, row: ports.SupplierRequest) -> dict[str, Any]:
        """Project at the original point, including post-commit refresh/mail status."""
        return cast(dict[str, Any], self.legacy.supplier_out(self.session, row))

    def attached(self, row: ports.SupplierRequest, ids: list[str]) -> Sequence[ports.Evidence]:
        """Keep attachment ownership/missing checks and existing ID ordering."""
        with supplier_errors_from_legacy():
            return cast(list[db.SupplierEvidence], self.legacy.attached(self.session, row, ids))

    def evidence(self, request_id: int) -> Iterable[ports.Evidence]:
        """Retain the portal's original un-ordered evidence query."""
        return self.session.scalars(
            select(db.SupplierEvidence).where(db.SupplierEvidence.request_id == request_id)
        )

    def evidence_out(self, file: ports.Evidence) -> dict[str, Any]:
        """Use the existing evidence transport projection, pending 10c/12."""
        return cast(dict[str, Any], self.legacy.evidence_out(file))

    def add_request(
        self,
        *,
        supplier: str,
        email: str,
        reporting_year: int,
        token_hash: str,
        expires_at: float,
        status: str,
    ) -> ports.SupplierRequest:
        """Stage the original request constructor without an extra flush."""
        row = db.SupplierRequest(
            supplier=supplier,
            email=email,
            reporting_year=reporting_year,
            token_hash=token_hash,
            expires_at=expires_at,
            status=status,
        )
        self.session.add(row)
        return row

    def tenant_id(self) -> str:
        """Retain the original session tenant/default used by invitation capability rows."""
        return cast(str, self.session.info.get("tenant_id", "legacy"))

    def add_capability(self, *, token_hash: str, tenant_id: str, request_id: int) -> None:
        """Stage the original capability in the same transaction."""
        self.session.add(
            db.SupplierCapability(token_hash=token_hash, tenant_id=tenant_id, request_id=request_id)
        )

    def capability(self, token_hash: str) -> object | None:
        """Find the old capability before optional deletion."""
        return self.session.get(db.SupplierCapability, token_hash)

    def delete_capability(self, capability: object) -> None:
        """Stage deletion without adding a flush or committing rotation early."""
        self.session.delete(capability)

    def mail(self, mail_id: int) -> ports.Mail | None:
        """Load the original outbox row for optional cancellation."""
        return self.session.get(db.MailOutbox, mail_id)

    def add_mail(
        self,
        *,
        recipient: str,
        subject: str,
        supplier_tenant_id: str,
        supplier_request_id: int,
        ciphertext: str,
        expires_at: float,
        claimed_until: float,
        attempts: int,
        delivered_at: float | None,
    ) -> ports.Mail:
        """Stage encrypted outbox data only; no sender or implicit flush."""
        mail = db.MailOutbox(
            recipient=recipient,
            subject=subject,
            supplier_tenant_id=supplier_tenant_id,
            supplier_request_id=supplier_request_id,
            ciphertext=ciphertext,
            expires_at=expires_at,
            claimed_until=claimed_until,
            attempts=attempts,
            delivered_at=delivered_at,
        )
        self.session.add(mail)
        return mail

    def event(
        self, row: ports.SupplierRequest, kind: str, actor: str, data: dict[str, Any]
    ) -> ports.Event:
        """Retain event add/request-version increment/flush in their original order."""
        return cast(db.SupplierEvent, self.legacy.event(self.session, row, kind, actor, data))

    def inventory(self, inventory_id: int) -> ports.Inventory:
        """Retain tenant-visible service lookup and HTTP diagnostic translation."""
        with supplier_errors_from_legacy():
            return self.service.get_inventory(self.session, inventory_id)

    def lineage(self, inventory_id: int) -> tuple[int, ports.AllocationState | None]:
        """Retain original lineage lookup, versioned state and stale-head behavior."""
        with supplier_errors_from_legacy():
            return cast(
                tuple[int, db.SupplierInventoryState | None],
                self.legacy.lineage(self.session, inventory_id),
            )

    def add_state(
        self, *, root_id: int, head_id: int, allocations: dict[str, Any]
    ) -> ports.AllocationState:
        """Stage the original lineage state; do not reserve or commit independently."""
        state = db.SupplierInventoryState(root_id=root_id, head_id=head_id, allocations=allocations)
        self.session.add(state)
        return state

    def prepare(
        self,
        row: ports.SupplierRequest,
        body: commands.Allocation,
        evidence: Sequence[ports.Evidence],
    ) -> dict[str, Any]:
        """Bridge validated command JSON to the existing allocation boundary and DTO."""
        with supplier_errors_from_legacy():
            return cast(
                dict[str, Any],
                self.legacy.prepare(
                    self.session,
                    row,
                    Allocation.model_validate(body.payload),
                    self.service,
                    evidence,
                ),
            )

    def snapshots(self, parent: ports.Inventory) -> list[dict[str, Any]]:
        """Keep the old deep-copy semantics and line-load point."""
        return cast(list[dict[str, Any]], self.legacy.snapshots(parent))

    def save_snapshot(
        self, parent: ports.Inventory, lines: list[dict[str, Any]], *, name: str
    ) -> ports.Inventory:
        """Preserve analytics, prior errors, line construction and explicit flush."""
        return cast(
            db.Inventory,
            self.legacy.save_snapshot(self.session, parent, lines, self.service, name=name),
        )

    def add_link(self, *, inventory_id: int, root_id: int, parent_id: int, event_id: int) -> None:
        """Stage the original append-only lineage link in the same transaction."""
        self.session.add(
            db.SupplierInventoryLink(
                inventory_id=inventory_id, root_id=root_id, parent_id=parent_id, event_id=event_id
            )
        )

    def flush(self) -> None:
        """Flush only when explicitly requested by the original workflow."""
        self.session.flush()

    def commit(self) -> None:
        """Commit only at the original workflow commit point."""
        self.session.commit()


class SupplierEvidenceStore(SupplierStore):
    """Additional borrowed-session evidence operations; final persistence is Step 11."""

    def list_evidence(self, request_id: int) -> Iterable[db.SupplierEvidence]:
        """Retain owner's creation-ordered listing, distinct from the portal query."""
        return self.session.scalars(
            select(db.SupplierEvidence)
            .where(db.SupplierEvidence.request_id == request_id)
            .order_by(db.SupplierEvidence.created_at)
        )

    def active_evidence(self, request_id: int) -> list[db.SupplierEvidence]:
        """Read the original non-withdrawn set before quota checks."""
        return list(
            self.session.scalars(
                select(db.SupplierEvidence).where(
                    db.SupplierEvidence.request_id == request_id,
                    db.SupplierEvidence.status != "withdrawn",
                )
            )
        )

    def mutable_attached(
        self, row: ports.SupplierRequest, ids: list[str]
    ) -> list[db.SupplierEvidence]:
        """Use the original attached helper at its live patch seam."""
        with supplier_errors_from_legacy():
            return cast(list[db.SupplierEvidence], self.legacy.attached(self.session, row, ids))

    def quota(self, tenant_id: str) -> db.SupplierQuota | None:
        """Read the original quota with the same tenant-bound session."""
        return self.session.get(db.SupplierQuota, tenant_id)

    def add_quota(self, *, tenant_id: str, size_bytes: int) -> db.SupplierQuota:
        """Stage a quota without changing its original flush boundary."""
        row = db.SupplierQuota(tenant_id=tenant_id, size_bytes=size_bytes)
        self.session.add(row)
        return row

    def add_evidence(
        self,
        *,
        id: str,
        request_id: int,
        filename: str,
        media_type: str,
        size_bytes: int,
        sha256: str,
        ciphertext: bytes,
        status: str,
        scan_result: str,
    ) -> db.SupplierEvidence:
        """Stage the existing evidence fields without changing transaction ownership."""
        row = db.SupplierEvidence(
            id=id,
            request_id=request_id,
            filename=filename,
            media_type=media_type,
            size_bytes=size_bytes,
            sha256=sha256,
            ciphertext=ciphertext,
            status=status,
            scan_result=scan_result,
        )
        self.session.add(row)
        return row

    def submission_events(self, request_id: int) -> Iterable[db.SupplierEvent]:
        """Retain unordered historical submission iteration before destructive withdrawal."""
        return self.session.scalars(
            select(db.SupplierEvent).where(
                db.SupplierEvent.request_id == request_id, db.SupplierEvent.kind == "submission"
            )
        )
