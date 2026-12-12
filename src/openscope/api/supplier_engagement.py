"""Supplier capabilities, encrypted evidence, delivery, append-only review and incorporation."""

import copy
import hashlib
import secrets
import time
from collections.abc import Callable, Iterator
from datetime import UTC, date, datetime
from typing import Annotated, Any, Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Header, HTTPException, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from openscope.api import db
from openscope.api.identity_security import cipher, digest, encrypt, mail_ready, throttle
from openscope.api.service import Service
from openscope.api.settings import Settings
from openscope.api.supplier_evidence import (
    FILE_COUNT_LIMIT,
    FILE_LIMIT,
    REQUEST_LIMIT,
    TENANT_LIMIT,
    decrypt_file,
    evidence_out,
    validate_file,
)
from openscope.api.supplier_inventory import (
    Allocation,
    Apply,
    Reverse,
    lineage,
    prepare,
    save_snapshot,
    snapshots,
)

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
Number = Annotated[float, Field(ge=0, le=1e30, allow_inf_nan=False)]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SupplierInvite(Model):
    supplier: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    email: str = Field(min_length=3, max_length=254, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    reporting_year: int = Field(ge=1900, le=2200)
    expires_in_days: int = Field(default=30, ge=1, le=90)
    delivery: Literal["manual", "email"] = "manual"


class Delivery(Model):
    expires_in_days: int = Field(default=30, ge=1, le=90)
    delivery: Literal["manual", "email"]


class SupplierSubmission(Model):
    scope1_tco2e: Number
    scope2_location_tco2e: Number
    scope2_market_tco2e: Number | None = None
    scope3_tco2e: Number | None = None
    methodology: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=10, max_length=5000)
    ]
    evidence_url: str | None = Field(default=None, max_length=2000, pattern=r"^https://[^\s]+$")
    evidence_ids: list[str] = Field(default_factory=list, max_length=FILE_COUNT_LIMIT)
    contact_name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
    ]
    assured: bool = False
    reported_gwp_set: Literal["AR5", "AR6"] | None = None
    period_start: date | None = None
    period_end: date | None = None
    boundary_description: Text | None = None

    @model_validator(mode="after")
    def explicit_period(self) -> "SupplierSubmission":
        if (self.period_start is None) != (self.period_end is None):
            raise ValueError("Supply both period start and end")
        if self.period_start and self.boundary_description is None:
            raise ValueError("An explicit period requires an organizational/operational boundary")
        if len(set(self.evidence_ids)) != len(self.evidence_ids):
            raise ValueError("Duplicate evidence IDs")
        return self


class SupplierReview(Model):
    decision: Literal["accepted", "changes_requested"]
    note: Text
    submission_id: int | None = Field(default=None, gt=0)
    expected_version: int | None = Field(default=None, gt=0)


def event(
    session: Session, row: db.SupplierRequest, kind: str, actor: str, data: dict[str, Any]
) -> db.SupplierEvent:
    record = db.SupplierEvent(request_id=row.id, kind=kind, actor=actor, data=data)
    session.add(record)
    row.version += 1
    session.flush()
    return record


def actor(request: Request) -> str:
    return (request.state.user or {}).get("email", "shared-mode-user")  # type: ignore[no-any-return]


def delivery_status(session: Session, row: db.SupplierRequest) -> str:
    if row.delivery_mail_id is None:
        return "manual"
    mail = session.get(db.MailOutbox, row.delivery_mail_id)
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
    row = session.get(db.SupplierRequest, request_id)
    if row is None:
        raise HTTPException(404, "Supplier request not found")
    return row


def attached(
    session: Session, row: db.SupplierRequest, ids: list[str]
) -> list[db.SupplierEvidence]:
    files = (
        list(
            session.scalars(
                select(db.SupplierEvidence).where(
                    db.SupplierEvidence.request_id == row.id, db.SupplierEvidence.id.in_(ids)
                )
            )
        )
        if ids
        else []
    )
    if len(files) != len(ids):
        raise HTTPException(404, "Evidence unavailable")
    return sorted(files, key=lambda f: f.id)


def editable(row: db.SupplierRequest) -> None:
    if row.status not in {"invited", "changes_requested"}:
        raise HTTPException(409, "Submission is locked pending review or already accepted")


def download(row: db.SupplierEvidence, settings: Settings) -> Response:
    if row.status != "clean":
        raise HTTPException(409, "Only scanned-clean evidence can be downloaded")
    return Response(
        decrypt_file(row, settings),
        media_type=row.media_type,
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(row.filename, safe='')}",
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "sandbox; default-src 'none'",
        },
    )


def router(
    database: db.Database,
    service: Service,
    get_session: Callable[..., Iterator[Session]],
    settings: Settings,
) -> APIRouter:
    api = APIRouter(tags=["supplier engagement"])
    SessionDep = Annotated[Session, Depends(get_session)]

    def queue_invitation(session: Session, row: db.SupplierRequest, token: str) -> None:
        mail_ready(settings)
        if settings.public_demo or not settings.auth_enabled:
            raise HTTPException(403, "Supplier email requires a private authenticated deployment")
        message = (
            f"You are invited to share {row.reporting_year} emissions evidence "
            f"for {row.supplier}.\n"
            f"{settings.public_url.rstrip('/')}/supplier-portal#token={token}\n"  # type: ignore[union-attr]
            "This private capability link expires. Do not forward it. No account is required.\n"
            "Attachments remain quarantined until scanned; "
            "contact your customer if scanning is delayed."
        )
        mail = db.MailOutbox(
            recipient=row.email,
            subject="OpenScope supplier evidence invitation",
            supplier_tenant_id=row.tenant_id,
            supplier_request_id=row.id,
            ciphertext=encrypt(settings, message),
            expires_at=row.expires_at,
            claimed_until=0,
            attempts=0,
            delivered_at=None,
        )
        session.add(mail)
        session.flush()
        row.delivery_mail_id = mail.id

    def cancel_mail(session: Session, row: db.SupplierRequest) -> None:
        if row.delivery_mail_id:
            old = session.get(db.MailOutbox, row.delivery_mail_id)
            if old and old.delivered_at is None:
                old.expires_at, old.ciphertext = time.time(), ""
        row.delivery_mail_id = None

    @api.post("/supplier-requests", status_code=201)
    def invite(body: SupplierInvite, session: SessionDep, request: Request) -> dict[str, Any]:
        token = secrets.token_urlsafe(32)
        row = db.SupplierRequest(
            supplier=body.supplier,
            email=body.email,
            reporting_year=body.reporting_year,
            token_hash=digest(token),
            expires_at=time.time() + body.expires_in_days * 86400,
            status="invited",
        )
        session.add(row)
        session.flush()
        session.add(
            db.SupplierCapability(
                token_hash=digest(token),
                tenant_id=session.info.get("tenant_id", "legacy"),
                request_id=row.id,
            )
        )
        if body.delivery == "email":
            queue_invitation(session, row, token)
        event(session, row, "invited", actor(request), {"delivery": body.delivery})
        session.commit()
        return {**supplier_out(session, row), "portal_path": f"/supplier-portal#token={token}"}

    @api.get("/supplier-requests")
    def requests(session: SessionDep) -> list[dict[str, Any]]:
        return [
            supplier_out(session, r)
            for r in session.scalars(
                select(db.SupplierRequest).order_by(db.SupplierRequest.id.desc())
            )
        ]

    @api.get("/supplier-requests/{request_id}/history")
    def history(request_id: int, session: SessionDep) -> list[dict[str, Any]]:
        owned(session, request_id)
        return [
            {
                "id": e.id,
                "kind": e.kind,
                "actor": e.actor,
                "occurred_at": e.occurred_at.isoformat(),
                "data": e.data,
            }
            for e in session.scalars(
                select(db.SupplierEvent)
                .where(db.SupplierEvent.request_id == request_id)
                .order_by(db.SupplierEvent.id)
            )
        ]

    @api.post("/supplier-requests/{request_id}/delivery")
    def redeliver(
        request_id: int, body: Delivery, session: SessionDep, request: Request
    ) -> dict[str, Any]:
        row = owned(session, request_id)
        if row.status == "revoked":
            raise HTTPException(409, "Revoked requests cannot be reactivated; create a new request")
        cancel_mail(session, row)
        old = session.get(db.SupplierCapability, row.token_hash)
        if old:
            session.delete(old)
        token = secrets.token_urlsafe(32)
        row.token_hash = digest(token)
        row.expires_at = time.time() + body.expires_in_days * 86400
        session.add(
            db.SupplierCapability(
                token_hash=row.token_hash, tenant_id=row.tenant_id, request_id=row.id
            )
        )
        if body.delivery == "email":
            queue_invitation(session, row, token)
        event(session, row, "invitation.rotated", actor(request), {"delivery": body.delivery})
        session.commit()
        return {**supplier_out(session, row), "portal_path": f"/supplier-portal#token={token}"}

    @api.post("/supplier-requests/{request_id}/revoke")
    def revoke(request_id: int, session: SessionDep, request: Request) -> dict[str, Any]:
        row = owned(session, request_id)
        row.status, row.expires_at = "revoked", time.time()
        cancel_mail(session, row)
        event(
            session,
            row,
            "revoked",
            actor(request),
            {"note": "Existing inventory snapshots are not silently changed"},
        )
        session.commit()
        return supplier_out(session, row)

    @api.post("/supplier-requests/{request_id}/review")
    def review(
        request_id: int, body: SupplierReview, session: SessionDep, request: Request
    ) -> dict[str, Any]:
        row = owned(session, request_id)
        if row.status != "submitted":
            raise HTTPException(409, "Only submitted requests can be reviewed")
        if body.expected_version is not None and body.expected_version != row.version:
            raise HTTPException(409, "Submission changed; refresh before reviewing")
        if body.submission_id is not None and body.submission_id != row.current_submission_id:
            raise HTTPException(409, "Review refers to a different submission revision")
        if (
            row.submission
            and row.submission.get("period_basis") == "explicit"
            and (body.submission_id is None or body.expected_version is None)
        ):
            raise HTTPException(
                422, "Review must identify the displayed submission and request version"
            )
        row.status = body.decision
        row.review = {
            "decision": body.decision,
            "note": body.note,
            "reviewer": actor(request),
            "submission_id": row.current_submission_id,
            "timestamp": datetime.now(UTC).isoformat(),
        }
        event(session, row, "review", actor(request), copy.deepcopy(row.review))
        session.commit()
        return supplier_out(session, row)

    @api.get("/supplier-requests/{request_id}/evidence")
    def files(request_id: int, session: SessionDep) -> list[dict[str, Any]]:
        owned(session, request_id)
        return [
            evidence_out(f)
            for f in session.scalars(
                select(db.SupplierEvidence)
                .where(db.SupplierEvidence.request_id == request_id)
                .order_by(db.SupplierEvidence.created_at)
            )
        ]

    @api.get("/supplier-requests/{request_id}/evidence/{file_id}/download")
    def internal_download(request_id: int, file_id: str, session: SessionDep) -> Response:
        row = owned(session, request_id)
        file = attached(session, row, [file_id])[0]
        return download(file, settings)

    def portal_session(
        request: Request, authorization: Annotated[str | None, Header()] = None
    ) -> Iterator[tuple[Session, db.SupplierRequest]]:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(401, "Supplier invitation token required")
        token = authorization[7:]
        if not token or len(token) > 128:
            raise HTTPException(404, "Invitation unavailable")
        ip = request.client.host if request.client else "unknown"
        if not throttle(database, f"supplier-ip:{ip}", limit=240) or not throttle(
            database, f"supplier-token:{digest(token)}", limit=120
        ):
            raise HTTPException(
                429, "Supplier request limit reached", headers={"Retry-After": "600"}
            )
        with database.sessions() as s:
            capability = s.get(db.SupplierCapability, digest(token))
            if capability is None:
                raise HTTPException(404, "Invitation expired, revoked or invalid")
            db.bind_tenant(s, capability.tenant_id)
            row = s.get(db.SupplierRequest, capability.request_id)
            if row is None or row.status == "revoked" or row.expires_at <= time.time():
                raise HTTPException(404, "Invitation expired, revoked or invalid")
            yield s, row

    PortalDep = Annotated[tuple[Session, db.SupplierRequest], Depends(portal_session)]

    @api.get("/supplier-portal/request", tags=["supplier portal"])
    def portal_get(pair: PortalDep) -> dict[str, Any]:
        s, row = pair
        return {
            "supplier": row.supplier,
            "reporting_year": row.reporting_year,
            "status": row.status,
            "submission": row.submission,
            "feedback": row.review.get("note") if row.review else None,
            "evidence": [
                evidence_out(e)
                for e in s.scalars(
                    select(db.SupplierEvidence).where(db.SupplierEvidence.request_id == row.id)
                )
            ],
        }

    @api.post("/supplier-portal/evidence", status_code=201, tags=["supplier portal"])
    async def upload(pair: PortalDep, file: Annotated[UploadFile, File()]) -> dict[str, Any]:
        s, row = pair
        editable(row)
        if settings.public_demo or not settings.auth_enabled:
            raise HTTPException(403, "Evidence uploads require a private authenticated deployment")
        content = await file.read(FILE_LIMIT + 1)
        filename, media_type = validate_file(file.filename or "", file.content_type or "", content)
        encrypted = cipher(settings).encrypt(content)
        files = list(
            s.scalars(
                select(db.SupplierEvidence).where(
                    db.SupplierEvidence.request_id == row.id,
                    db.SupplierEvidence.status != "withdrawn",
                )
            )
        )
        if (
            len(files) >= FILE_COUNT_LIMIT
            or sum(f.size_bytes for f in files) + len(content) > REQUEST_LIMIT
        ):
            raise HTTPException(413, "Supplier request evidence quota exceeded")
        quota = s.get(db.SupplierQuota, row.tenant_id)
        if quota is None:
            quota = db.SupplierQuota(tenant_id=row.tenant_id, size_bytes=0)
            s.add(quota)
        if quota.size_bytes + len(content) > TENANT_LIMIT:
            raise HTTPException(413, "Workspace evidence quota exceeded")
        quota.size_bytes += len(content)
        record = db.SupplierEvidence(
            id=secrets.token_hex(16),
            request_id=row.id,
            filename=filename,
            media_type=media_type,
            size_bytes=len(content),
            sha256=hashlib.sha256(content).hexdigest(),
            ciphertext=encrypted,
            status="quarantined",
            scan_result="Awaiting malware scan",
        )
        s.add(record)
        event(
            s,
            row,
            "evidence.uploaded",
            "supplier-capability",
            {"evidence_id": record.id, "sha256": record.sha256, "size_bytes": len(content)},
        )
        s.commit()
        return evidence_out(record)

    @api.get("/supplier-portal/evidence/{file_id}/download", tags=["supplier portal"])
    def portal_download(file_id: str, pair: PortalDep) -> Response:
        s, row = pair
        return download(attached(s, row, [file_id])[0], settings)

    @api.post("/supplier-portal/evidence/{file_id}/withdraw", tags=["supplier portal"])
    def withdraw(file_id: str, pair: PortalDep) -> dict[str, Any]:
        s, row = pair
        editable(row)
        file = attached(s, row, [file_id])[0]
        for old in s.scalars(
            select(db.SupplierEvent).where(
                db.SupplierEvent.request_id == row.id, db.SupplierEvent.kind == "submission"
            )
        ):
            if file_id in old.data.get("evidence_ids", []):
                raise HTTPException(
                    409, "Historical submission evidence is retained, not overwritten"
                )
        if file.status == "withdrawn":
            raise HTTPException(409, "Evidence already withdrawn")
        quota = s.get(db.SupplierQuota, row.tenant_id)
        if quota:
            quota.size_bytes -= file.size_bytes
        file.status, file.ciphertext = "withdrawn", b""
        event(
            s,
            row,
            "evidence.withdrawn",
            "supplier-capability",
            {"evidence_id": file.id, "sha256": file.sha256},
        )
        s.commit()
        return evidence_out(file)

    @api.post("/supplier-portal/request", tags=["supplier portal"])
    def portal_submit(body: SupplierSubmission, pair: PortalDep) -> dict[str, Any]:
        s, row = pair
        editable(row)
        files = attached(s, row, body.evidence_ids)
        if any(f.status != "clean" for f in files):
            raise HTTPException(
                409, "Evidence must complete a clean malware scan before submission"
            )
        start, end = date(row.reporting_year, 1, 1), date(row.reporting_year, 12, 31)
        if body.period_start and (body.period_start != start or body.period_end != end):
            raise HTTPException(422, "Submission period must match the requested calendar year")
        data = body.model_dump(mode="json")
        data.update(
            submitted_at=datetime.now(UTC).isoformat(),
            period_start=(body.period_start or start).isoformat(),
            period_end=(body.period_end or end).isoformat(),
            period_basis="explicit" if body.period_start else "request-year-legacy",
            evidence=[{"id": f.id, "sha256": f.sha256, "filename": f.filename} for f in files],
        )
        record = event(s, row, "submission", "supplier-capability", data)
        row.submission, row.status, row.current_submission_id = data, "submitted", record.id
        row.review = None
        s.commit()
        return {"status": "submitted", "submission_id": record.id}

    def incorporation_evidence(s: Session, row: db.SupplierRequest) -> list[db.SupplierEvidence]:
        return attached(s, row, (row.submission or {}).get("evidence_ids", []))

    @api.post("/supplier-requests/{request_id}/incorporation/preview")
    def preview(request_id: int, body: Allocation, session: SessionDep) -> dict[str, Any]:
        row = owned(session, request_id)
        prepared = prepare(session, row, body, service, incorporation_evidence(session, row))
        return {k: v for k, v in prepared.items() if k not in {"after", "removed"}}

    @api.post("/supplier-requests/{request_id}/incorporation", status_code=201)
    def incorporate(
        request_id: int, body: Apply, session: SessionDep, request: Request
    ) -> dict[str, Any]:
        row = owned(session, request_id)
        allocation = Allocation.model_validate(body.model_dump(exclude={"preview_token"}))
        prepared = prepare(session, row, allocation, service, incorporation_evidence(session, row))
        if not secrets.compare_digest(body.preview_token, prepared["preview_token"]):
            raise HTTPException(409, "Preview is stale or inputs changed; preview again")
        parent = service.get_inventory(session, body.inventory_id)
        root, state = lineage(session, parent.id)
        if state is None:
            state = db.SupplierInventoryState(root_id=root, head_id=parent.id, allocations={})
            session.add(state)
        new = save_snapshot(
            session, parent, prepared["after"], service, name=f"{parent.name} + {row.supplier}"
        )
        record = event(
            session,
            row,
            "inventory.incorporated",
            actor(request),
            {
                "input": allocation.model_dump(mode="json"),
                "source_inventory_id": parent.id,
                "result_inventory_id": new.id,
                "allocated_tco2e": prepared["allocated_tco2e"],
                "removed": prepared["removed"],
                "added": prepared["added"],
                "preview_token": body.preview_token,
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
        session.add(
            db.SupplierInventoryLink(
                inventory_id=new.id, root_id=root, parent_id=parent.id, event_id=record.id
            )
        )
        session.commit()
        return {
            "inventory_id": new.id,
            "incorporation_event_id": record.id,
            "root_inventory_id": root,
            "allocated_tco2e": prepared["allocated_tco2e"],
        }

    @api.post("/supplier-requests/{request_id}/incorporation/reverse", status_code=201)
    def reverse(
        request_id: int, body: Reverse, session: SessionDep, request: Request
    ) -> dict[str, Any]:
        row = owned(session, request_id)
        parent = service.get_inventory(session, body.inventory_id)
        root, state = lineage(session, parent.id)
        active = state.allocations.get(str(row.id)) if state else None
        if not active or active["event_id"] != body.incorporation_event_id:
            raise HTTPException(409, "No matching active incorporation to reverse")
        current = snapshots(parent)
        ids = {line["activity"]["activity_id"] for line in current}
        if active["activity_id"] not in ids or any(
            line["activity"]["activity_id"] in ids for line in active["removed"]
        ):
            raise HTTPException(409, "Inventory cannot be safely reversed; reconcile the lineage")
        restored = [
            line for line in current if line["activity"]["activity_id"] != active["activity_id"]
        ] + active["removed"]
        new = save_snapshot(session, parent, restored, service, name=f"{parent.name} (reversed)")
        record = event(
            session,
            row,
            "inventory.reversed",
            actor(request),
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
        session.add(
            db.SupplierInventoryLink(
                inventory_id=new.id, root_id=root, parent_id=parent.id, event_id=record.id
            )
        )
        session.commit()
        return {"inventory_id": new.id, "reversal_event_id": record.id, "root_inventory_id": root}

    return api
