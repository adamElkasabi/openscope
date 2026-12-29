"""Period locks and restatement HTTP routes; closure semantics stay in application use cases."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from openscope.accounting.domain.evidence import METHODOLOGY_VERSION
from openscope.interfaces.api.dependencies import WorkspaceBindings
from openscope.interfaces.api.schemas import assurance as assurance_schemas
from openscope.workspace.application.errors import Conflict


def router(bindings: WorkspaceBindings) -> APIRouter:
    """Build this feature's routes over explicit existing service/session bindings."""
    service = bindings.service
    SessionDep = Annotated[Session, Depends(bindings.get_session)]
    api = APIRouter(prefix="/api")

    def actor_of(request: Request) -> str:
        """Attribute closures and restatements to the authenticated operator."""
        user = request.state.user
        return str(user["email"]) if user is not None else "shared-mode"

    def require_admin(request: Request) -> None:
        """Only workspace administrators close a year; shared mode has no roles."""
        user = request.state.user
        if user is not None and user["role"] != "admin":
            raise HTTPException(403, "Only workspace administrators can lock a reporting period")

    @api.get("/periods", tags=["assurance"])
    def list_periods(session: SessionDep) -> assurance_schemas.PeriodsOut:
        return service.assurance.periods_out(session)

    @api.post("/periods/{year}/lock", status_code=201, tags=["assurance"])
    def lock_period(
        year: int,
        request: Request,
        session: SessionDep,
        body: assurance_schemas.PeriodLockIn | None = None,
    ) -> assurance_schemas.PeriodLockOut:
        require_admin(request)
        try:
            row = service.assurance.lock_period(
                session,
                year=year,
                actor=actor_of(request),
                note=(body.note if body is not None else ""),
                methodology_version=METHODOLOGY_VERSION,
                enforce_segregation=request.state.user is not None,
            )
        except Conflict as exc:
            raise HTTPException(409, str(exc)) from exc
        return service.assurance.lock_out(row)

    @api.get("/periods/{year}/assurance", tags=["assurance"])
    def assurance_bundle(year: int, session: SessionDep) -> assurance_schemas.AssuranceBundleOut:
        return service.assurance.bundle(session, year)

    return api
