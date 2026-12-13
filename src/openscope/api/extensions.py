"""PCAF portfolios, partial ESRS tagging and supplier engagement HTTP workflows."""

import hashlib
import json
from collections.abc import Callable, Iterator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from openscope import xbrl, xbrl_catalog
from openscope.api import db
from openscope.api.service import Service
from openscope.api.settings import Settings
from openscope.pcaf import _v2 as pcaf_methods
from openscope.pcaf.dispatch import calculate as calculate_portfolio
from openscope.pcaf.schemas import v1, v2


class XbrlOptions(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    taxonomy_id: str = Field(default=xbrl_catalog.TAXONOMY_ID, max_length=100)
    entity_identifier: str = Field(default="", max_length=200)
    entity_scheme: str = Field(default="https://standards.iso.org/iso/17442", max_length=500)
    prior_id: int | None = Field(default=None, gt=0)
    base_id: int | None = Field(default=None, gt=0)
    net_revenue: float | None = Field(default=None, gt=0)
    revenue_currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    ets_share: float | None = Field(default=None, ge=0, le=1)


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
        return pcaf_methods.coverage_matrix()

    @api.get("/pcaf/templates", tags=["PCAF"])
    def pcaf_templates() -> dict[str, Any]:
        return pcaf_methods.templates()

    @api.post("/pcaf/calculate", tags=["PCAF"])
    def calculate(body: v2.Portfolio | v1.Portfolio, session: SessionDep) -> dict[str, Any]:
        if isinstance(body, v2.Portfolio):
            check_frozen_valuations(body, session, reserve=False)
        return calculate_portfolio(body)

    @api.post("/pcaf/portfolios", status_code=201, tags=["PCAF"])
    def save_portfolio(body: v2.Portfolio | v1.Portfolio, session: SessionDep) -> dict[str, Any]:
        if isinstance(body, v2.Portfolio):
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

    @api.get("/xbrl/taxonomies", tags=["disclosure"])
    def taxonomies() -> dict[str, Any]:
        return xbrl_catalog.catalog()

    def xbrl_disclosure(inventory_id: int, options: XbrlOptions, session: Session) -> Any:
        try:
            xbrl_catalog.require_taxonomy(options.taxonomy_id)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return service.disclosure(
            session,
            service.get_inventory(session, inventory_id),
            framework="esrs",
            prior_id=options.prior_id,
            base_id=options.base_id,
            net_revenue=options.net_revenue,
            revenue_currency=options.revenue_currency,
            ets_share=options.ets_share,
        )

    @api.get("/inventories/{inventory_id}/disclosure/tagging", tags=["disclosure"])
    def tagging(
        inventory_id: int, options: Annotated[XbrlOptions, Query()], session: SessionDep
    ) -> dict[str, Any]:
        return xbrl.tagging_report(
            xbrl_disclosure(inventory_id, options, session), options.taxonomy_id
        )

    @api.get("/inventories/{inventory_id}/disclosure/xbrl/validation", tags=["disclosure"])
    def validate_xbrl(
        inventory_id: int, options: Annotated[XbrlOptions, Query()], session: SessionDep
    ) -> dict[str, Any]:
        d = xbrl_disclosure(inventory_id, options, session)
        return xbrl.validation_report(
            d, options.entity_identifier, options.entity_scheme, options.taxonomy_id
        )

    @api.get("/inventories/{inventory_id}/disclosure/xbrl", tags=["disclosure"])
    @api.get("/inventories/{inventory_id}/disclosure/xbrl/bundle", tags=["disclosure"])
    def export_xbrl(
        inventory_id: int,
        options: Annotated[XbrlOptions, Query()],
        session: SessionDep,
        request: Request,
    ) -> Response:
        d = xbrl_disclosure(inventory_id, options, session)
        bundle = request.url.path.endswith("/bundle")
        try:
            body = (xbrl.export_bundle if bundle else xbrl.to_xbrl)(
                d, options.entity_identifier, options.entity_scheme, options.taxonomy_id
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return Response(
            body,
            media_type="application/zip" if bundle else "application/xbrl+xml",
            headers={
                "Content-Disposition": 'attachment; filename="openscope-esrs.'
                + ("zip" if bundle else "xbrl")
                + '"',
                "Cache-Control": "no-store",
                "X-OpenScope-Validation": "generated-supported-subset",
            },
        )

    from openscope.api.supplier_engagement import router as supplier_router

    api.include_router(supplier_router(database, service, get_session, settings))

    return api


def check_frozen_valuations(body: v2.Portfolio, session: Session, *, reserve: bool) -> None:
    """Unique tenant/property/origination ledger serializes concurrent first snapshots.

    Nested transaction isolates a concurrent unique-key conflict without aborting the
    portfolio transaction. The losing transaction re-reads and compares the winner.
    """
    tenant = session.info.get("tenant_id", "legacy")
    for e in body.exposures:
        if not isinstance(e, v2.Included) or not isinstance(e.asset, v2.Building):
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
