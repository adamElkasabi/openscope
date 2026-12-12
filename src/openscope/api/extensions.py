"""PCAF portfolios, partial ESRS tagging and supplier engagement HTTP workflows."""

import hashlib
import json
import secrets
import time
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from openscope import pcaf, pcaf_v2, xbrl
from openscope.api import db
from openscope.api.auth import digest
from openscope.api.service import Service
from openscope.api.settings import Settings


class SupplierInvite(BaseModel):
    supplier: str = Field(min_length=1, max_length=200)
    email: str = Field(min_length=3, max_length=254, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    reporting_year: int = Field(ge=1900, le=2200)
    expires_in_days: int = Field(default=30, ge=1, le=90)


class SupplierSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scope1_tco2e: pcaf.NonNegative
    scope2_location_tco2e: pcaf.NonNegative
    scope2_market_tco2e: pcaf.NonNegative | None = None
    scope3_tco2e: pcaf.NonNegative | None = None
    methodology: str = Field(min_length=10, max_length=5000)
    evidence_url: str | None = Field(default=None, max_length=2000, pattern=r"^https://[^\s]+$")
    contact_name: str = Field(min_length=1, max_length=200)
    assured: bool = False


class SupplierReview(BaseModel):
    decision: Literal["accepted", "changes_requested"]
    note: str = Field(min_length=1, max_length=2000)


def supplier_out(row: db.SupplierRequest) -> dict[str, Any]:
    return {
        "id": row.id,
        "supplier": row.supplier,
        "email": row.email,
        "reporting_year": row.reporting_year,
        "status": row.status,
        "expires_at": row.expires_at,
        "submission": row.submission,
        "review": row.review,
    }


def router(
    database: db.Database,
    service: Service,
    get_session: Callable[..., Iterator[Session]],
    settings: Settings,
) -> APIRouter:
    api = APIRouter(prefix="/api")
    SessionDep = Annotated[Session, Depends(get_session)]

    @api.get("/pcaf/methodology", tags=["PCAF"])
    def methodology() -> dict[str, Any]:
        return pcaf_v2.coverage_matrix()

    @api.get("/pcaf/templates", tags=["PCAF"])
    def pcaf_templates() -> dict[str, Any]:
        return pcaf_v2.templates()

    @api.post("/pcaf/calculate", tags=["PCAF"])
    def calculate(body: pcaf_v2.Portfolio | pcaf.Portfolio, session: SessionDep) -> dict[str, Any]:
        if isinstance(body, pcaf_v2.Portfolio):
            check_frozen_valuations(body, session, reserve=False)
        return (
            pcaf_v2.calculate(body) if isinstance(body, pcaf_v2.Portfolio) else pcaf.calculate(body)
        )

    @api.post("/pcaf/portfolios", status_code=201, tags=["PCAF"])
    def save_portfolio(
        body: pcaf_v2.Portfolio | pcaf.Portfolio, session: SessionDep
    ) -> dict[str, Any]:
        if isinstance(body, pcaf_v2.Portfolio):
            check_frozen_valuations(body, session, reserve=True)
        row = db.PortfolioRow(data=body.model_dump(mode="json"), result=calculate(body, session))
        session.add(row)
        session.commit()
        return {"id": row.id, "data": row.data, "result": row.result}

    @api.get("/pcaf/portfolios", tags=["PCAF"])
    def portfolios(session: SessionDep) -> list[dict[str, Any]]:
        return [
            {"id": r.id, "data": r.data, "result": r.result}
            for r in session.scalars(select(db.PortfolioRow).order_by(db.PortfolioRow.id.desc()))
        ]

    @api.get("/pcaf/portfolios/{portfolio_id}", tags=["PCAF"])
    def portfolio(portfolio_id: int, session: SessionDep) -> dict[str, Any]:
        row = session.get(db.PortfolioRow, portfolio_id)
        if row is None:
            raise HTTPException(404, "Portfolio not found")
        return {"id": row.id, "data": row.data, "result": row.result}

    @api.get("/inventories/{inventory_id}/disclosure/tagging", tags=["disclosure"])
    def tagging(inventory_id: int, session: SessionDep) -> dict[str, Any]:
        d = service.disclosure(
            session, service.get_inventory(session, inventory_id), framework="esrs"
        )
        return xbrl.tagging_report(d)

    @api.get("/inventories/{inventory_id}/disclosure/xbrl", tags=["disclosure"])
    def export_xbrl(
        inventory_id: int,
        session: SessionDep,
        entity_identifier: Annotated[str, Query(min_length=1, max_length=200)],
        entity_scheme: Annotated[
            str, Query(min_length=1, max_length=500, pattern=r"^https?://[^\s]+$")
        ],
        prior_id: int | None = None,
        base_id: int | None = None,
    ) -> Response:
        d = service.disclosure(
            session,
            service.get_inventory(session, inventory_id),
            framework="esrs",
            prior_id=prior_id,
            base_id=base_id,
        )
        try:
            body = xbrl.to_xbrl(d, entity_identifier, entity_scheme)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return Response(
            body,
            media_type="application/xbrl+xml",
            headers={"Content-Disposition": 'attachment; filename="openscope-esrs.xbrl"'},
        )

    @api.post("/supplier-requests", status_code=201, tags=["supplier engagement"])
    def invite(body: SupplierInvite, session: SessionDep) -> dict[str, Any]:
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
        session.commit()
        # Returned only at creation; fragment avoids putting secrets in server/access logs.
        return {**supplier_out(row), "portal_path": f"/supplier-portal#token={token}"}

    @api.get("/supplier-requests", tags=["supplier engagement"])
    def requests(session: SessionDep) -> list[dict[str, Any]]:
        return [
            supplier_out(r)
            for r in session.scalars(
                select(db.SupplierRequest).order_by(db.SupplierRequest.id.desc())
            )
        ]

    def owned(session: Session, request_id: int) -> db.SupplierRequest:
        row = session.get(db.SupplierRequest, request_id)
        if row is None:
            raise HTTPException(404, "Supplier request not found")
        return row

    @api.post("/supplier-requests/{request_id}/revoke", tags=["supplier engagement"])
    def revoke(request_id: int, session: SessionDep) -> dict[str, Any]:
        row = owned(session, request_id)
        row.status = "revoked"
        row.expires_at = time.time()
        session.commit()
        return supplier_out(row)

    @api.post("/supplier-requests/{request_id}/review", tags=["supplier engagement"])
    def review(
        request_id: int, body: SupplierReview, session: SessionDep, request: Request
    ) -> dict[str, Any]:
        row = owned(session, request_id)
        if row.status != "submitted":
            raise HTTPException(409, "Only submitted requests can be reviewed")
        row.status = body.decision
        row.review = {
            "decision": body.decision,
            "note": body.note,
            "reviewer": (request.state.user or {}).get("email", "legacy-user"),
            "timestamp": datetime.now(UTC).isoformat(),
        }
        session.commit()
        return supplier_out(row)

    # Resolve a high-entropy capability globally, then enforce tenant ORM and PostgreSQL RLS.
    # Return no internal identifiers, emails, tenant data or review metadata to the supplier.
    def portal_session(
        authorization: Annotated[str | None, Header()] = None,
    ) -> Iterator[tuple[Session, db.SupplierRequest]]:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(401, "Supplier invitation token required")
        token = authorization[7:]
        if len(token) > 128:
            raise HTTPException(404, "Invitation unavailable")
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
        _, row = pair
        return {
            "supplier": row.supplier,
            "reporting_year": row.reporting_year,
            "status": row.status,
            "submission": row.submission,
            "feedback": row.review.get("note") if row.review else None,
        }

    @api.post("/supplier-portal/request", tags=["supplier portal"])
    def portal_submit(body: SupplierSubmission, pair: PortalDep) -> dict[str, Any]:
        s, row = pair
        if row.status not in ("invited", "changes_requested"):
            raise HTTPException(409, "Submission is locked pending review or already accepted")
        data = body.model_dump(mode="json")
        data["submitted_at"] = datetime.now(UTC).isoformat()
        row.submission = data
        row.status = "submitted"
        s.commit()
        return {"status": "submitted"}

    return api


def check_frozen_valuations(body: pcaf_v2.Portfolio, session: Session, *, reserve: bool) -> None:
    """Unique tenant/property/origination ledger serializes concurrent first snapshots.

    Nested transaction isolates a concurrent unique-key conflict without aborting the
    portfolio transaction. The losing transaction re-reads and compares the winner.
    """
    tenant = session.info.get("tenant_id", "legacy")
    for e in body.exposures:
        if not isinstance(e, pcaf_v2.Included) or not isinstance(e.asset, pcaf_v2.Building):
            continue
        if e.valuation is None:
            continue
        key = hashlib.sha256(
            json.dumps(
                [e.asset.country, e.asset.property_id, e.origination_date.isoformat()]
            ).encode()
        ).hexdigest()
        snapshot = {
            k: v
            for k, v in e.valuation.model_dump(mode="json").items()
            if k in {"basis", "amount", "currency", "as_of", "first_accounting_date"}
        }
        row = session.get(db.PcafValuationLock, (tenant, key))
        if row is None and reserve and e.valuation.basis == "latest_property_value_frozen":
            try:
                with session.begin_nested():
                    session.add(db.PcafValuationLock(key=key, valuation=snapshot))
                    session.flush()
            except IntegrityError:
                pass  # A competing first snapshot won the unique key; compare below.
            row = session.get(db.PcafValuationLock, (tenant, key))
            if row is None:
                raise HTTPException(409, "Could not reserve frozen valuation; retry")
        if row is not None and row.valuation != snapshot:
            raise HTTPException(
                409,
                "Property fallback valuation is frozen by an earlier saved snapshot; "
                "amount, currency, valuation date and first accounting date must remain unchanged",
            )
