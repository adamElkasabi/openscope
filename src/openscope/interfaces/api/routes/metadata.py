"""Metadata HTTP routes; preserve original signatures, decorators and response semantics."""

from fastapi import (
    APIRouter,
)

from openscope import __version__
from openscope.interfaces.api.dependencies import WorkspaceBindings
from openscope.interfaces.api.schemas import metadata as metadata_schemas


def router(bindings: WorkspaceBindings) -> APIRouter:
    """Build this feature's routes over explicit existing service/session/effect bindings."""
    service = bindings.service
    api = APIRouter(prefix="/api")

    @api.get("/health", tags=["meta"])
    def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    @api.get("/meta", tags=["meta"])
    def meta() -> metadata_schemas.Meta:
        return service.catalog.meta()

    return api
