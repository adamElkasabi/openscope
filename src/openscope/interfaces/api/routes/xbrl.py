"""XBRL HTTP endpoints with original wire contracts and caller-scoped dependencies."""

from collections.abc import Callable, Iterator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from openscope.interfaces.api.schemas.xbrl import XbrlOptions as XbrlOptions
from openscope.interfaces.api.workspace_contract import WorkspaceService
from openscope.reporting import composition as xbrl
from openscope.reporting.domain import xbrl_catalog
from openscope.reporting.domain.models import Disclosure


def router(
    get_session: Callable[..., Iterator[Session]],
    service: WorkspaceService,
) -> APIRouter:
    """Build endpoints without constructing concrete stores or shared resources."""
    api = APIRouter(prefix="/api")
    SessionDep = Annotated[Session, Depends(get_session)]

    @api.get("/xbrl/taxonomies", tags=["disclosure"])
    def taxonomies() -> dict[str, Any]:
        return xbrl_catalog.catalog()

    def xbrl_disclosure(inventory_id: int, options: XbrlOptions, session: Session) -> Disclosure:
        try:
            xbrl_catalog.require_taxonomy(options.taxonomy_id)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return service.reporting.disclosure(
            session,
            service.inventories.get_inventory(session, inventory_id),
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

    return api
