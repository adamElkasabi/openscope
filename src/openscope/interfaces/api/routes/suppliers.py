"""Supplier commands, evidence and portal routes; no concrete persistence or crypto assembly."""

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Request, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from openscope.infrastructure.persistence.sqlalchemy import models as db
from openscope.interfaces.api.error_mapping import supplier_errors
from openscope.interfaces.api.schemas.supplier_allocation import (
    Allocation,
    Apply,
    Reverse,
)
from openscope.interfaces.api.schemas.supplier_engagement import Delivery as Delivery
from openscope.interfaces.api.schemas.supplier_engagement import Model as Model
from openscope.interfaces.api.schemas.supplier_engagement import Number as Number
from openscope.interfaces.api.schemas.supplier_engagement import SupplierInvite as SupplierInvite
from openscope.interfaces.api.schemas.supplier_engagement import SupplierReview as SupplierReview
from openscope.interfaces.api.schemas.supplier_engagement import (
    SupplierSubmission as SupplierSubmission,
)
from openscope.interfaces.api.schemas.supplier_engagement import Text as Text
from openscope.suppliers.application import commands
from openscope.suppliers.application import evidence as evidence_cases
from openscope.suppliers.application import incorporation as incorporation_cases
from openscope.suppliers.application import requests as request_cases
from openscope.suppliers.application import submissions as submission_cases
from openscope.suppliers.application.models import EvidenceContext, SupplierContext


@dataclass(frozen=True)
class SupplierBindings:
    """Only effects already consumed by supplier HTTP handlers; callbacks remain live."""

    get_session: Callable[..., Iterator[Session]]
    portal_session: Callable[..., Iterator[tuple[Session, db.SupplierRequest]]]
    context: Callable[[Session], SupplierContext]
    evidence_context: Callable[[Session], EvidenceContext]
    actor: Callable[[Request], str]
    owned: Callable[[Session, int], db.SupplierRequest]
    attached: Callable[[Session, db.SupplierRequest, list[str]], list[db.SupplierEvidence]]
    download: Callable[[db.SupplierEvidence], Response]


def router(bindings: SupplierBindings) -> APIRouter:
    """Build supplier and portal endpoints over application contexts and shared dependencies."""
    api = APIRouter(tags=["supplier engagement"])
    SessionDep = Annotated[Session, Depends(bindings.get_session)]

    @api.post("/supplier-requests", status_code=201)
    def invite(body: SupplierInvite, session: SessionDep, request: Request) -> dict[str, Any]:
        with supplier_errors():
            return request_cases.invite(
                bindings.context(session),
                commands.Invite(
                    body.supplier,
                    body.email,
                    body.reporting_year,
                    body.expires_in_days,
                    body.delivery,
                ),
                lambda: bindings.actor(request),
            )

    @api.get("/supplier-requests")
    def requests(session: SessionDep) -> list[dict[str, Any]]:
        with supplier_errors():
            return request_cases.requests(bindings.context(session))

    @api.get("/supplier-requests/{request_id}/history")
    def history(request_id: int, session: SessionDep) -> list[dict[str, Any]]:
        with supplier_errors():
            return request_cases.history(bindings.context(session), request_id)

    @api.post("/supplier-requests/{request_id}/delivery")
    def redeliver(
        request_id: int, body: Delivery, session: SessionDep, request: Request
    ) -> dict[str, Any]:
        with supplier_errors():
            return request_cases.redeliver(
                bindings.context(session),
                request_id,
                commands.Delivery(body.expires_in_days, body.delivery),
                lambda: bindings.actor(request),
            )

    @api.post("/supplier-requests/{request_id}/revoke")
    def revoke(request_id: int, session: SessionDep, request: Request) -> dict[str, Any]:
        with supplier_errors():
            return request_cases.revoke(
                bindings.context(session), request_id, lambda: bindings.actor(request)
            )

    @api.post("/supplier-requests/{request_id}/review")
    def review(
        request_id: int, body: SupplierReview, session: SessionDep, request: Request
    ) -> dict[str, Any]:
        with supplier_errors():
            return submission_cases.review(
                bindings.context(session),
                request_id,
                commands.Review(
                    body.decision, body.note, body.submission_id, body.expected_version
                ),
                lambda: bindings.actor(request),
            )

    @api.get("/supplier-requests/{request_id}/evidence")
    def files(request_id: int, session: SessionDep) -> list[dict[str, Any]]:
        with supplier_errors():
            return evidence_cases.files(bindings.evidence_context(session), request_id)

    @api.get("/supplier-requests/{request_id}/evidence/{file_id}/download")
    def internal_download(request_id: int, file_id: str, session: SessionDep) -> Response:
        row = bindings.owned(session, request_id)
        file = bindings.attached(session, row, [file_id])[0]
        return bindings.download(file)

    PortalDep = Annotated[tuple[Session, db.SupplierRequest], Depends(bindings.portal_session)]

    @api.get("/supplier-portal/request", tags=["supplier portal"])
    def portal_get(pair: PortalDep) -> dict[str, Any]:
        s, row = pair
        with supplier_errors():
            return submission_cases.portal_get(bindings.context(s), row)

    @api.post("/supplier-portal/evidence", status_code=201, tags=["supplier portal"])
    async def upload(pair: PortalDep, file: Annotated[UploadFile, File()]) -> dict[str, Any]:
        s, row = pair
        with supplier_errors():
            return await evidence_cases.upload(bindings.evidence_context(s), row, file)

    @api.get("/supplier-portal/evidence/{file_id}/download", tags=["supplier portal"])
    def portal_download(file_id: str, pair: PortalDep) -> Response:
        s, row = pair
        return bindings.download(bindings.attached(s, row, [file_id])[0])

    @api.post("/supplier-portal/evidence/{file_id}/withdraw", tags=["supplier portal"])
    def withdraw(file_id: str, pair: PortalDep) -> dict[str, Any]:
        s, row = pair
        with supplier_errors():
            return evidence_cases.withdraw(bindings.evidence_context(s), row, file_id)

    @api.post("/supplier-portal/request", tags=["supplier portal"])
    def portal_submit(body: SupplierSubmission, pair: PortalDep) -> dict[str, Any]:
        s, row = pair
        with supplier_errors():
            return submission_cases.submit(
                bindings.context(s),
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
                bindings.context(session),
                request_id,
                commands.Allocation(body.inventory_id, body.model_dump(mode="json")),
            )

    @api.post("/supplier-requests/{request_id}/incorporation", status_code=201)
    def incorporate(
        request_id: int, body: Apply, session: SessionDep, request: Request
    ) -> dict[str, Any]:
        with supplier_errors():
            return incorporation_cases.apply(
                bindings.context(session),
                request_id,
                commands.Allocation(
                    body.inventory_id, body.model_dump(mode="json", exclude={"preview_token"})
                ),
                body.preview_token,
                lambda: bindings.actor(request),
            )

    @api.post("/supplier-requests/{request_id}/incorporation/reverse", status_code=201)
    def reverse(
        request_id: int, body: Reverse, session: SessionDep, request: Request
    ) -> dict[str, Any]:
        with supplier_errors():
            return incorporation_cases.reverse(
                bindings.context(session),
                request_id,
                commands.Reverse(body.inventory_id, body.incorporation_event_id, body.reason),
                lambda: bindings.actor(request),
            )

    return api
