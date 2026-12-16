"""PCAF portfolios, partial ESRS tagging and supplier engagement HTTP workflows."""

from collections.abc import Callable, Iterator

from fastapi import APIRouter, HTTPException
from sqlalchemy.orm import Session

from openscope.api import db
from openscope.api.service import Service
from openscope.infrastructure.files.pcaf_templates import templates
from openscope.infrastructure.persistence.pcaf_snapshots import SqlAlchemySnapshotStore
from openscope.infrastructure.system.settings import Settings
from openscope.interfaces.api.schemas.xbrl import XbrlOptions as XbrlOptions
from openscope.pcaf.application.ports import FrozenValuationConflict
from openscope.pcaf.schemas import v2


def router(
    database: db.Database,
    service: Service,
    get_session: Callable[..., Iterator[Session]],
    settings: Settings,
) -> APIRouter:
    """Temporary aggregate factory preserving the old signature and route order."""
    from openscope.api.supplier_engagement import router as supplier_router
    from openscope.interfaces.api.routes import pcaf
    from openscope.interfaces.api.routes import xbrl as xbrl_routes

    api = APIRouter(prefix="/api")
    # Child PCAF/XBRL factories already own /api; avoid applying that prefix twice.
    combined = APIRouter()
    combined.include_router(pcaf.router(get_session, SqlAlchemySnapshotStore, templates))
    combined.include_router(xbrl_routes.router(get_session, service))
    api.include_router(supplier_router(database, service, get_session, settings))
    combined.include_router(api)
    return combined


def check_frozen_valuations(body: v2.Portfolio, session: Session, *, reserve: bool) -> None:
    """Compatibility delegate preserving the existing helper's HTTP conflict semantics."""
    try:
        SqlAlchemySnapshotStore(session).check_frozen_valuations(body, reserve=reserve)
    except FrozenValuationConflict as exc:
        raise HTTPException(409, str(exc)) from exc
