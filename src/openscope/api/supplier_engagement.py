"""Supplier capabilities, encrypted evidence, delivery, append-only review and incorporation."""

import hashlib
import secrets
import sys
import time
from collections.abc import Callable, Iterator
from datetime import UTC as UTC
from datetime import date
from datetime import datetime as datetime
from typing import Annotated, Any, Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Header, HTTPException, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from openscope.api import db
from openscope.api.identity_security import cipher, digest, throttle
from openscope.api.identity_security import encrypt as encrypt
from openscope.api.identity_security import mail_ready as mail_ready
from openscope.api.service import Service
from openscope.api.settings import Settings
from openscope.api.supplier_composition import context as supplier_context
from openscope.api.supplier_errors import supplier_errors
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
)
from openscope.api.supplier_inventory import lineage as lineage
from openscope.api.supplier_inventory import prepare as prepare
from openscope.api.supplier_inventory import save_snapshot as save_snapshot
from openscope.api.supplier_inventory import snapshots as snapshots
from openscope.suppliers.application import commands
from openscope.suppliers.application import incorporation as incorporation_cases
from openscope.suppliers.application import requests as request_cases
from openscope.suppliers.application import submissions as submission_cases
from openscope.suppliers.application.models import SupplierContext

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

    def _context(session: Session) -> SupplierContext:
        return supplier_context(session, service, settings, legacy=sys.modules[__name__])

    @api.post("/supplier-requests", status_code=201)
    def invite(body: SupplierInvite, session: SessionDep, request: Request) -> dict[str, Any]:
        with supplier_errors():
            return request_cases.invite(
                _context(session),
                commands.Invite(
                    body.supplier,
                    body.email,
                    body.reporting_year,
                    body.expires_in_days,
                    body.delivery,
                ),
                lambda: actor(request),
            )

    @api.get("/supplier-requests")
    def requests(session: SessionDep) -> list[dict[str, Any]]:
        with supplier_errors():
            return request_cases.requests(_context(session))

    @api.get("/supplier-requests/{request_id}/history")
    def history(request_id: int, session: SessionDep) -> list[dict[str, Any]]:
        with supplier_errors():
            return request_cases.history(_context(session), request_id)

    @api.post("/supplier-requests/{request_id}/delivery")
    def redeliver(
        request_id: int, body: Delivery, session: SessionDep, request: Request
    ) -> dict[str, Any]:
        with supplier_errors():
            return request_cases.redeliver(
                _context(session),
                request_id,
                commands.Delivery(body.expires_in_days, body.delivery),
                lambda: actor(request),
            )

    @api.post("/supplier-requests/{request_id}/revoke")
    def revoke(request_id: int, session: SessionDep, request: Request) -> dict[str, Any]:
        with supplier_errors():
            return request_cases.revoke(_context(session), request_id, lambda: actor(request))

    @api.post("/supplier-requests/{request_id}/review")
    def review(
        request_id: int, body: SupplierReview, session: SessionDep, request: Request
    ) -> dict[str, Any]:
        with supplier_errors():
            return submission_cases.review(
                _context(session),
                request_id,
                commands.Review(
                    body.decision, body.note, body.submission_id, body.expected_version
                ),
                lambda: actor(request),
            )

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
        with supplier_errors():
            return submission_cases.portal_get(_context(s), row)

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
        with supplier_errors():
            return submission_cases.submit(
                _context(s),
                row,
                commands.Submission(
                    body.model_dump(mode="json"),
                    body.period_start,
                    body.period_end,
                    list(body.evidence_ids),
                ),
            )

    @api.post("/supplier-requests/{request_id}/incorporation/preview")
    def preview(request_id: int, body: Allocation, session: SessionDep) -> dict[str, Any]:
        with supplier_errors():
            return incorporation_cases.preview(
                _context(session),
                request_id,
                commands.Allocation(body.inventory_id, body.model_dump(mode="json")),
            )

    @api.post("/supplier-requests/{request_id}/incorporation", status_code=201)
    def incorporate(
        request_id: int, body: Apply, session: SessionDep, request: Request
    ) -> dict[str, Any]:
        with supplier_errors():
            return incorporation_cases.apply(
                _context(session),
                request_id,
                commands.Allocation(
                    body.inventory_id, body.model_dump(mode="json", exclude={"preview_token"})
                ),
                body.preview_token,
                lambda: actor(request),
            )

    @api.post("/supplier-requests/{request_id}/incorporation/reverse", status_code=201)
    def reverse(
        request_id: int, body: Reverse, session: SessionDep, request: Request
    ) -> dict[str, Any]:
        with supplier_errors():
            return incorporation_cases.reverse(
                _context(session),
                request_id,
                commands.Reverse(body.inventory_id, body.incorporation_event_id, body.reason),
                lambda: actor(request),
            )

    return api
