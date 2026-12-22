"""Disclosure HTTP routes; preserve original signatures, decorators and response semantics."""

from typing import Annotated, Literal

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
)
from fastapi.responses import Response
from sqlalchemy.orm import Session

from openscope.accounting.domain.energy import GridMix
from openscope.infrastructure.serialization import disclosure
from openscope.interfaces.api.dependencies import WorkspaceBindings
from openscope.interfaces.api.schemas import disclosure as disclosure_schemas
from openscope.reporting.domain.models import Disclosure


def router(bindings: WorkspaceBindings) -> APIRouter:
    """Build this feature's routes over explicit existing service/session/effect bindings."""
    service = bindings.service
    SessionDep = Annotated[Session, Depends(bindings.get_session)]
    api = APIRouter(prefix="/api")

    def _disclosure(
        inventory_id: int,
        session: Session,
        framework: Literal["esrs", "issb"],
        prior_id: int | None,
        base_id: int | None,
        net_revenue: float | None,
        revenue_currency: str | None,
        ets_share: float | None,
        grid: tuple[float | None, float | None, float | None] = (None, None, None),
    ) -> Disclosure:
        grid_mix = None
        if any(v is not None for v in grid):
            fossil, nuclear, renewable = (v or 0.0 for v in grid)
            try:
                grid_mix = GridMix(fossil / 100, nuclear / 100, renewable / 100)
            except ValueError as exc:
                raise HTTPException(422, f"Grid mix: {exc}") from exc
        return service.reporting.disclosure(
            session,
            service.inventories.get_inventory(session, inventory_id),
            framework=framework,
            prior_id=prior_id,
            base_id=base_id,
            net_revenue=net_revenue,
            revenue_currency=revenue_currency,
            ets_share=ets_share / 100 if ets_share is not None else None,
            grid_mix=grid_mix,
        )

    @api.get("/inventories/{inventory_id}/disclosure", tags=["disclosure"])
    def inventory_disclosure(
        inventory_id: int,
        session: SessionDep,
        framework: Literal["esrs", "issb"] = "esrs",
        prior_id: int | None = None,
        base_id: int | None = None,
        net_revenue: Annotated[float | None, Query(gt=0)] = None,
        revenue_currency: Annotated[str | None, Query(max_length=3)] = None,
        ets_share: Annotated[float | None, Query(ge=0, le=100)] = None,
        grid_fossil: Annotated[float | None, Query(ge=0, le=100)] = None,
        grid_nuclear: Annotated[float | None, Query(ge=0, le=100)] = None,
        grid_renewable: Annotated[float | None, Query(ge=0, le=100)] = None,
    ) -> disclosure_schemas.DisclosureOut:
        d = _disclosure(inventory_id, session, framework, prior_id, base_id, net_revenue,
                        revenue_currency, ets_share,
                        (grid_fossil, grid_nuclear, grid_renewable))  # fmt: skip
        return disclosure_schemas.DisclosureOut.model_validate(d.as_dict())

    @api.get("/inventories/{inventory_id}/disclosure/export", tags=["disclosure"])
    def export_disclosure(
        inventory_id: int,
        session: SessionDep,
        format: Literal["csv", "md", "json"] = "csv",
        framework: Literal["esrs", "issb"] = "esrs",
        prior_id: int | None = None,
        base_id: int | None = None,
        net_revenue: Annotated[float | None, Query(gt=0)] = None,
        revenue_currency: Annotated[str | None, Query(max_length=3)] = None,
        ets_share: Annotated[float | None, Query(ge=0, le=100)] = None,
        grid_fossil: Annotated[float | None, Query(ge=0, le=100)] = None,
        grid_nuclear: Annotated[float | None, Query(ge=0, le=100)] = None,
        grid_renewable: Annotated[float | None, Query(ge=0, le=100)] = None,
    ) -> Response:
        d = _disclosure(inventory_id, session, framework, prior_id, base_id, net_revenue,
                        revenue_currency, ets_share,
                        (grid_fossil, grid_nuclear, grid_renewable))  # fmt: skip
        body, media = {
            "csv": (disclosure.to_csv, "text/csv"),
            "md": (disclosure.to_markdown, "text/markdown"),
            "json": (disclosure.to_json, "application/json"),
        }[format]
        name = f"openscope-{framework}-e1-{d.reporting_year or inventory_id}.{format}"
        if framework == "issb":
            name = f"openscope-ifrs-s2-ghg-{d.reporting_year or inventory_id}.{format}"
        return Response(
            body(d),
            media_type=f"{media}; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{name}"'},
        )

    return api
