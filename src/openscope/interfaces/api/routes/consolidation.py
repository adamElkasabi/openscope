"""Entity registry and group consolidation HTTP routes; rules stay in application use cases."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from openscope.interfaces.api.dependencies import WorkspaceBindings
from openscope.interfaces.api.schemas import consolidation as consolidation_schemas
from openscope.workspace.application import consolidation as consolidation_cases
from openscope.workspace.application.errors import Conflict


def router(bindings: WorkspaceBindings) -> APIRouter:
    """Build this feature's routes over explicit existing service/session bindings."""
    service = bindings.service
    SessionDep = Annotated[Session, Depends(bindings.get_session)]
    api = APIRouter(prefix="/api")

    def actor_of(request: Request) -> str:
        """Attribute entity registration to the authenticated operator."""
        user = request.state.user
        return str(user["email"]) if user is not None else "shared-mode"

    @api.get("/entities", tags=["consolidation"])
    def list_entities(session: SessionDep) -> list[consolidation_schemas.EntityOut]:
        return service.consolidation.entities_out(session)

    @api.post("/entities", status_code=201, tags=["consolidation"])
    def create_entity(
        body: consolidation_schemas.EntityIn, request: Request, session: SessionDep
    ) -> consolidation_schemas.EntityOut:
        draft = consolidation_cases.EntityDraft(
            code=body.code,
            name=body.name,
            kind=body.kind,
            parent_code=body.parent_code,
            active_from_year=body.active_from_year,
            active_to_year=body.active_to_year,
        )
        try:
            row = service.consolidation.create_entity(session, draft, actor=actor_of(request))
        except Conflict as exc:
            raise HTTPException(409, str(exc)) from exc
        return consolidation_schemas.EntityOut(
            id=row.id,
            code=row.code,
            name=row.name,
            kind=row.kind,
            parent_code=row.parent_code,
            active_from_year=row.active_from_year,
            active_to_year=row.active_to_year,
            created_by=row.created_by,
            created_at=row.created_at,
        )

    @api.get("/consolidation/{year}", tags=["consolidation"])
    def consolidated_year(year: int, session: SessionDep) -> consolidation_schemas.ConsolidationOut:
        return service.consolidation.consolidated(session, year)

    return api
