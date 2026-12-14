"""PCAF portfolios, partial ESRS tagging and supplier engagement HTTP workflows."""

from collections.abc import Callable, Iterator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from openscope.api import db
from openscope.api.service import Service
from openscope.api.settings import Settings
from openscope.infrastructure.files.pcaf_templates import templates
from openscope.infrastructure.persistence.pcaf_snapshots import SqlAlchemySnapshotStore
from openscope.pcaf.application import snapshots
from openscope.pcaf.application.ports import FrozenValuationConflict
from openscope.pcaf.domain.coverage import coverage_matrix
from openscope.pcaf.schemas import v1, v2
from openscope.reporting import composition as xbrl
from openscope.reporting.domain import xbrl_catalog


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
        return coverage_matrix()

    @api.get("/pcaf/templates", tags=["PCAF"])
    def pcaf_templates() -> dict[str, Any]:
        return templates()

    @api.post("/pcaf/calculate", tags=["PCAF"])
    def calculate(body: v2.Portfolio | v1.Portfolio, session: SessionDep) -> dict[str, Any]:
        try:
            return snapshots.calculate_snapshot(body, SqlAlchemySnapshotStore(session))
        except FrozenValuationConflict as exc:
            raise HTTPException(409, str(exc)) from exc

    @api.post("/pcaf/portfolios", status_code=201, tags=["PCAF"])
    def save_portfolio(body: v2.Portfolio | v1.Portfolio, session: SessionDep) -> dict[str, Any]:
        try:
            return snapshots.save_snapshot(body, SqlAlchemySnapshotStore(session))
        except FrozenValuationConflict as exc:
            raise HTTPException(409, str(exc)) from exc

    @api.get("/pcaf/portfolios", tags=["PCAF"])
    def portfolios(session: SessionDep) -> list[dict[str, Any]]:
        return snapshots.list_snapshots(SqlAlchemySnapshotStore(session))

    @api.get("/pcaf/portfolios/{portfolio_id}", tags=["PCAF"])
    def portfolio(portfolio_id: int, session: SessionDep) -> dict[str, Any]:
        row = snapshots.get_snapshot(portfolio_id, SqlAlchemySnapshotStore(session))
        if row is None:
            raise HTTPException(404, "Portfolio not found")
        return row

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
    """Compatibility delegate preserving the existing helper's HTTP conflict semantics."""
    try:
        SqlAlchemySnapshotStore(session).check_frozen_valuations(body, reserve=reserve)
    except FrozenValuationConflict as exc:
        raise HTTPException(409, str(exc)) from exc
