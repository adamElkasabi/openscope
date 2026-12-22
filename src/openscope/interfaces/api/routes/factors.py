"""Factors HTTP routes; preserve original signatures, decorators and response semantics."""

from typing import Annotated

from fastapi import (
    APIRouter,
    Query,
)

from openscope.interfaces.api.dependencies import WorkspaceBindings
from openscope.interfaces.api.schemas import factors as factors_schemas


def router(bindings: WorkspaceBindings) -> APIRouter:
    """Build this feature's routes over explicit existing service/session/effect bindings."""
    service = bindings.service
    api = APIRouter(prefix="/api")

    @api.get("/factors", tags=["factors"])
    def factors(
        search: str | None = None,
        scope: Annotated[int | None, Query(ge=1, le=3)] = None,
        spend_only: bool = False,
        limit: Annotated[int, Query(ge=1, le=2000)] = 50,
        offset: Annotated[int, Query(ge=0)] = 0,
    ) -> factors_schemas.FactorPage:
        return service.catalog.factors(search, scope, spend_only, limit, offset)

    return api
