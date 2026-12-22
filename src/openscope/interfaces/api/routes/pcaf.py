"""PCAF HTTP endpoints with original wire contracts and caller-scoped dependencies."""

from collections.abc import Callable, Iterator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from openscope.interfaces.api.schemas.xbrl import XbrlOptions as XbrlOptions
from openscope.pcaf.application import snapshots
from openscope.pcaf.application.ports import FrozenValuationConflict, SnapshotStore
from openscope.pcaf.domain.coverage import coverage_matrix
from openscope.pcaf.schemas import v1, v2


def router(
    get_session: Callable[..., Iterator[Session]],
    store: Callable[[Session], SnapshotStore],
    templates: Callable[[], dict[str, Any]],
) -> APIRouter:
    """Build endpoints without constructing concrete stores or shared resources."""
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
            return snapshots.calculate_snapshot(body, store(session))
        except FrozenValuationConflict as exc:
            raise HTTPException(409, str(exc)) from exc

    @api.post("/pcaf/portfolios", status_code=201, tags=["PCAF"])
    def save_portfolio(body: v2.Portfolio | v1.Portfolio, session: SessionDep) -> dict[str, Any]:
        try:
            return snapshots.save_snapshot(body, store(session))
        except FrozenValuationConflict as exc:
            raise HTTPException(409, str(exc)) from exc

    @api.get("/pcaf/portfolios", tags=["PCAF"])
    def portfolios(session: SessionDep) -> list[dict[str, Any]]:
        return snapshots.list_snapshots(store(session))

    @api.get("/pcaf/portfolios/{portfolio_id}", tags=["PCAF"])
    def portfolio(portfolio_id: int, session: SessionDep) -> dict[str, Any]:
        row = snapshots.get_snapshot(portfolio_id, store(session))
        if row is None:
            raise HTTPException(404, "Portfolio not found")
        return row

    return api
