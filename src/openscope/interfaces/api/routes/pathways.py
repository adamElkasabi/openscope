"""Pathways HTTP routes; preserve original signatures, decorators and response semantics."""

from typing import Annotated, Literal

from fastapi import (
    APIRouter,
    Depends,
)
from fastapi.responses import Response
from sqlalchemy.orm import Session

from openscope.infrastructure.serialization import planning_targets as target_renderers
from openscope.interfaces.api.dependencies import WorkspaceBindings
from openscope.interfaces.api.schemas import planning as planning_schemas
from openscope.planning.domain.models import Scenario


def router(bindings: WorkspaceBindings) -> APIRouter:
    """Build this feature's routes over explicit existing service/session/effect bindings."""
    service = bindings.service
    SessionDep = Annotated[Session, Depends(bindings.get_session)]
    api = APIRouter(prefix="/api")

    @api.post("/inventories/{inventory_id}/pathway", tags=["pathways"])
    def inventory_pathway(
        inventory_id: int, scenario: Scenario, session: SessionDep
    ) -> planning_schemas.PathwayOut:
        return service.reporting.pathway(
            service.inventories.get_inventory(session, inventory_id), scenario
        )

    @api.post("/inventories/{inventory_id}/pathway/e1-4", tags=["pathways"])
    def export_targets(
        inventory_id: int,
        scenario: Scenario,
        session: SessionDep,
        format: Literal["csv", "md", "json"] = "md",
    ) -> Response:
        """ESRS E1-4 GHG emission reduction targets for the scenario, as a file."""
        d = service.reporting.targets(
            service.inventories.get_inventory(session, inventory_id), scenario
        )
        body, media = {
            "csv": (target_renderers.to_csv, "text/csv"),
            "md": (target_renderers.to_markdown, "text/markdown"),
            "json": (target_renderers.to_json, "application/json"),
        }[format]
        name = f"openscope-esrs-e1-4-{d.base_year}-{d.target_year}.{format}"
        return Response(
            body(d),
            media_type=f"{media}; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{name}"'},
        )

    @api.get("/pathway/demo-scenario", tags=["pathways"])
    def demo_scenario() -> Scenario:
        return service.demo.demo_scenario()

    return api
