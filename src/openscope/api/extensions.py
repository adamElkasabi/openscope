"""PCAF portfolios, partial ESRS tagging and supplier engagement HTTP workflows."""

import hashlib
import json
from collections.abc import Callable, Iterator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from openscope import pcaf, pcaf_v2, xbrl
from openscope.api import db
from openscope.api.service import Service
from openscope.api.settings import Settings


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

    from openscope.api.supplier_engagement import router as supplier_router

    api.include_router(supplier_router(database, service, get_session, settings))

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
