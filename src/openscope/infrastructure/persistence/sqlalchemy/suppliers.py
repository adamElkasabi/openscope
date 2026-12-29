"""Consumed supplier/evidence repositories borrowing the existing tenant-bound transaction."""

from __future__ import annotations

import copy
from collections.abc import Iterable
from typing import Any, cast

from sqlalchemy import select
from sqlalchemy.orm import Session

from openscope.infrastructure.persistence.sqlalchemy import models as db
from openscope.suppliers.application import ports


class SupplierRepository:
    """Keep query, stage, flush and commit ownership unchanged."""

    def __init__(self, session: Session) -> None:
        """Borrow, never close, the caller session."""
        self.session = session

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

    def evidence(self, request_id: int) -> Iterable[ports.Evidence]:
        """Retain the portal's original un-ordered evidence query."""
        return self.session.scalars(
            select(db.SupplierEvidence).where(db.SupplierEvidence.request_id == request_id)
        )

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

    def add_state(
        self, *, root_id: int, head_id: int, allocations: dict[str, Any]
    ) -> ports.AllocationState:
        """Stage the original lineage state; do not reserve or commit independently."""
        state = db.SupplierInventoryState(root_id=root_id, head_id=head_id, allocations=allocations)
        self.session.add(state)
        return state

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


class SupplierEvidenceRepository(SupplierRepository):
    """Keep query, stage, flush and commit ownership unchanged."""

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


def request(session: Session, request_id: int) -> db.SupplierRequest | None:
    """Read a tenant-visible request by primary key, without opening a session."""
    return session.get(db.SupplierRequest, request_id)


def attached_files(session: Session, request_id: int, ids: list[str]) -> list[db.SupplierEvidence]:
    """Keep the empty-ID short circuit and original request/ID predicates."""
    return (
        list(
            session.scalars(
                select(db.SupplierEvidence).where(
                    db.SupplierEvidence.request_id == request_id, db.SupplierEvidence.id.in_(ids)
                )
            )
        )
        if ids
        else []
    )


def inventory(session: Session, inventory_id: int) -> db.Inventory | None:
    """Read the existing tenant-visible inventory by primary key."""
    return session.get(db.Inventory, inventory_id)


def submission(session: Session, submission_id: int) -> db.SupplierEvent | None:
    """Read the historical submission before existing eligibility policy runs."""
    return session.get(db.SupplierEvent, submission_id)


def lineage_state(
    session: Session, inventory_id: int
) -> tuple[int, db.SupplierInventoryState | None]:
    """Keep link/root/composite tenant key reads and ordering unchanged."""
    link = session.get(db.SupplierInventoryLink, inventory_id)
    root = link.root_id if link else inventory_id
    tenant = session.info.get("tenant_id", "legacy")
    state = session.get(db.SupplierInventoryState, (tenant, root))
    return root, state


def event(
    session: Session, row: db.SupplierRequest, kind: str, actor: str, data: dict[str, Any]
) -> db.SupplierEvent:
    """Stage event, advance request version, then flush at the original boundary."""
    record = db.SupplierEvent(request_id=row.id, kind=kind, actor=actor, data=data)
    session.add(record)
    row.version += 1
    session.flush()
    return record


def snapshots(inv: db.Inventory) -> list[dict[str, Any]]:
    """Deep-copy existing line evidence without introducing a new read boundary."""
    return [
        {
            "activity": copy.deepcopy(line.activity),
            "result": copy.deepcopy(line.result),
            "evidence": copy.deepcopy(getattr(line, "evidence", None)),
        }
        for line in inv.lines
    ]


def stage_snapshot(
    session: Session,
    parent: db.Inventory,
    lines: list[dict[str, Any]],
    summary: dict[str, Any],
    *,
    name: str,
) -> db.Inventory:
    """Stage copy-on-write snapshot using already-computed analytics, then flush."""
    row = db.Inventory(
        name=name[:200],
        source="supplier",
        gwp_set=parent.gwp_set,
        reporting_year=parent.reporting_year,
        summary=summary,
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
                evidence=copy.deepcopy(line.get("evidence")),
            )
        )
    session.add(row)
    session.flush()
    return row
