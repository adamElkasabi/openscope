"""Supplier capabilities, encrypted evidence, delivery, append-only review and incorporation."""

import hashlib as hashlib
import secrets as secrets
import sys
import time
from collections.abc import Callable, Iterator
from datetime import UTC as UTC
from datetime import datetime as datetime
from typing import Any, cast
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from openscope.api import db
from openscope.api.identity_security import cipher as cipher
from openscope.api.identity_security import digest, throttle
from openscope.api.identity_security import encrypt as encrypt
from openscope.api.identity_security import mail_ready as mail_ready
from openscope.api.service import Service
from openscope.api.supplier_composition import EvidenceBindings, evidence_context
from openscope.api.supplier_composition import context as supplier_context
from openscope.api.supplier_errors import supplier_errors
from openscope.api.supplier_evidence import FILE_COUNT_LIMIT as FILE_COUNT_LIMIT
from openscope.api.supplier_evidence import FILE_LIMIT as FILE_LIMIT
from openscope.api.supplier_evidence import REQUEST_LIMIT as REQUEST_LIMIT
from openscope.api.supplier_evidence import TENANT_LIMIT as TENANT_LIMIT
from openscope.api.supplier_evidence import decrypt_file as decrypt_file
from openscope.api.supplier_evidence import evidence_out as evidence_out
from openscope.api.supplier_evidence import validate_file as validate_file
from openscope.api.supplier_inventory import lineage as lineage
from openscope.api.supplier_inventory import prepare as prepare
from openscope.api.supplier_inventory import save_snapshot as save_snapshot
from openscope.api.supplier_inventory import snapshots as snapshots
from openscope.infrastructure.persistence.sqlalchemy import suppliers as repository
from openscope.infrastructure.system.settings import Settings
from openscope.interfaces.api.routes.suppliers import SupplierBindings
from openscope.interfaces.api.schemas.supplier_engagement import Delivery as Delivery
from openscope.interfaces.api.schemas.supplier_engagement import Model as Model
from openscope.interfaces.api.schemas.supplier_engagement import Number as Number
from openscope.interfaces.api.schemas.supplier_engagement import SupplierInvite as SupplierInvite
from openscope.interfaces.api.schemas.supplier_engagement import SupplierReview as SupplierReview
from openscope.interfaces.api.schemas.supplier_engagement import (
    SupplierSubmission as SupplierSubmission,
)
from openscope.interfaces.api.schemas.supplier_engagement import Text as Text
from openscope.suppliers.application import evidence as evidence_cases


def event(
    session: Session, row: db.SupplierRequest, kind: str, actor: str, data: dict[str, Any]
) -> db.SupplierEvent:
    """Keep the live compatibility seam over native event/version persistence."""
    return repository.event(session, row, kind, actor, data)


def actor(request: Request) -> str:
    return (request.state.user or {}).get("email", "shared-mode-user")  # type: ignore[no-any-return]


def delivery_status(session: Session, row: db.SupplierRequest) -> str:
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
    row = repository.request(session, request_id)
    if row is None:
        raise HTTPException(404, "Supplier request not found")
    return row


def attached(
    session: Session, row: db.SupplierRequest, ids: list[str]
) -> list[db.SupplierEvidence]:
    files = repository.attached_files(session, row.id, ids)
    if len(files) != len(ids):
        raise HTTPException(404, "Evidence unavailable")
    return sorted(files, key=lambda f: f.id)


def editable(row: db.SupplierRequest) -> None:
    if row.status not in {"invited", "changes_requested"}:
        raise HTTPException(409, "Submission is locked pending review or already accepted")


def download(row: db.SupplierEvidence, settings: Settings) -> Response:
    with supplier_errors():
        content = evidence_cases.download(row, EvidenceBindings(settings, sys.modules[__name__]))
    return Response(
        content,
        media_type=row.media_type,
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(row.filename, safe='')}",
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "sandbox; default-src 'none'",
        },
    )


def route_bindings(
    database: db.Database,
    service: Service,
    get_session: Callable[..., Iterator[Session]],
    settings: Settings,
) -> SupplierBindings:
    """Temporary live old helper bindings; delete after Step13 consumer migration."""
    from openscope.interfaces.api.dependencies import supplier_portal

    return SupplierBindings(
        get_session,
        supplier_portal(
            database,
            throttle=lambda key, **kw: throttle(database, key, **kw),
            digest=lambda value: digest(value),
            clock=lambda: time.time(),
        ),
        lambda session: supplier_context(session, service, settings, legacy=sys.modules[__name__]),
        lambda session: evidence_context(session, service, settings, legacy=sys.modules[__name__]),
        lambda request: actor(request),
        lambda session, request_id: owned(session, request_id),
        lambda session, row, ids: attached(session, row, ids),
        lambda row: download(row, settings),
    )


def router(
    database: db.Database,
    service: Service,
    get_session: Callable[..., Iterator[Session]],
    settings: Settings,
) -> APIRouter:
    """Temporary historical factory signature; no endpoint or dependency implementation."""
    from openscope.interfaces.api.routes.suppliers import router as native_router

    return native_router(route_bindings(database, service, get_session, settings))
