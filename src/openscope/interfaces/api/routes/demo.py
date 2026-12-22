"""Demo HTTP routes; preserve original signatures, decorators and response semantics."""

from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
)
from sqlalchemy.orm import Session

from openscope.interfaces.api.dependencies import WorkspaceBindings
from openscope.interfaces.api.schemas import workspace as workspace_schemas


def router(bindings: WorkspaceBindings) -> APIRouter:
    """Build this feature's routes over explicit existing service/session/effect bindings."""
    service = bindings.service
    SessionDep = Annotated[Session, Depends(bindings.get_session)]
    api = APIRouter(prefix="/api")

    @api.post("/demo", tags=["meta"])
    def load_demo(session: SessionDep) -> workspace_schemas.DemoOut:
        return service.demo.load_demo(session)

    return api
