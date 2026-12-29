"""Inventories HTTP routes; preserve original signatures, decorators and response semantics."""

from typing import Annotated, Literal

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
)
from sqlalchemy.orm import Session

from openscope.accounting.domain.evidence import METHODOLOGY_VERSION
from openscope.interfaces.api.dependencies import WorkspaceBindings
from openscope.interfaces.api.schemas import inventory as inventory_schemas


def router(bindings: WorkspaceBindings) -> APIRouter:
    """Build this feature's routes over explicit existing service/session/effect bindings."""
    service, settings = bindings.service, bindings.settings
    SessionDep = Annotated[Session, Depends(bindings.get_session)]
    read_upload = bindings.read_upload
    api = APIRouter(prefix="/api")

    methodology_version = METHODOLOGY_VERSION

    def actor_of(request: Request) -> str:
        """Attribute restatements to the authenticated operator."""
        user = request.state.user
        return str(user["email"]) if user is not None else "shared-mode"

    @api.get("/inventories", tags=["inventories"])
    def list_inventories(session: SessionDep) -> list[inventory_schemas.InventoryOut]:
        rows = bindings.inventory_listing(session)
        return [service.inventories.inventory_out(r) for r in rows]

    @api.post("/inventories", status_code=201, tags=["inventories"])
    async def create_inventory(
        session: SessionDep,
        request: Request,
        file: Annotated[UploadFile, File(description="Activities CSV")],
        name: Annotated[str, Form(min_length=1, max_length=200)],
        gwp_set: Annotated[Literal["AR5", "AR6"], Form()] = "AR6",
        reporting_year: Annotated[int | None, Form()] = None,
        derive_cat3: Annotated[bool, Form()] = False,
        restatement_reason: Annotated[str | None, Form(max_length=500)] = None,
    ) -> inventory_schemas.InventoryDetail:
        reason = (restatement_reason or "").strip()
        locked = service.assurance.is_locked(session, reporting_year)
        if reason and not locked:
            raise HTTPException(400, "restatement_reason only applies to a locked reporting year")
        if locked and not reason:
            raise HTTPException(
                409,
                f"{reporting_year} is locked; supply restatement_reason to supersede it",
            )
        original = (
            service.assurance.previous_inventory(session, reporting_year)
            if locked and reporting_year is not None
            else None
        )
        content = await read_upload(file)
        row = service.inventories.create_inventory_from_csv(
            session,
            content,
            name=name,
            gwp_set=gwp_set,
            reporting_year=reporting_year,
            derive_cat3=derive_cat3,
            actor=actor_of(request),
        )
        if locked and reason and reporting_year is not None:
            service.assurance.restate(
                session,
                year=reporting_year,
                original=original,
                replacement=row.id,
                reason=reason,
                actor=actor_of(request),
                methodology_version=methodology_version,
            )
        return service.inventories.inventory_out(row, detail=True)  # type: ignore[return-value]

    @api.get("/inventories/{inventory_id}", tags=["inventories"])
    def get_inventory(inventory_id: int, session: SessionDep) -> inventory_schemas.InventoryDetail:
        row = service.inventories.get_inventory(session, inventory_id)
        return service.inventories.inventory_out(row, detail=True)  # type: ignore[return-value]

    @api.get("/inventories/{inventory_id}/lines", tags=["inventories"])
    def inventory_lines(
        inventory_id: int,
        session: SessionDep,
        scope: Annotated[int | None, Query(ge=1, le=3)] = None,
    ) -> list[inventory_schemas.LineOut]:
        inv = service.inventories.get_inventory(session, inventory_id)
        return [
            service.inventories.line_out(r) for r in inv.lines if scope is None or r.scope == scope
        ]

    @api.post(
        "/inventories/{inventory_id}/recalculations",
        status_code=201,
        tags=["inventories"],
    )
    def recalculate_inventory(
        inventory_id: int,
        body: inventory_schemas.RecalculationIn,
        request: Request,
        session: SessionDep,
    ) -> inventory_schemas.RecalculationOut:
        previous = service.inventories.get_inventory(session, inventory_id)
        reason = body.reason.strip()
        if not reason:
            raise HTTPException(400, "A recalculation requires a stated reason")
        name = (body.name or f"{previous.name} (recalculated)")[:200]
        row = service.inventories.recalculate(session, previous, name=name, actor=actor_of(request))
        if previous.reporting_year is not None:
            service.assurance.restate(
                session,
                year=previous.reporting_year,
                original=previous.id,
                replacement=row.id,
                reason=reason,
                actor=actor_of(request),
                trigger="recalculation",
                methodology_version=methodology_version,
            )
        return service.inventories.recalculation_out(previous, row)

    @api.delete("/inventories/{inventory_id}", status_code=204, tags=["inventories"])
    def delete_inventory(inventory_id: int, session: SessionDep) -> None:
        if settings.public_demo:
            raise HTTPException(403, "Deleting is disabled in the public demo")
        if bindings.inventory_protected(session, inventory_id):
            raise HTTPException(
                409, "Supplier incorporation history protects this inventory; use reversal"
            )
        row = service.inventories.get_inventory(session, inventory_id)
        if service.assurance.is_locked(session, row.reporting_year):
            raise HTTPException(
                409,
                f"{row.reporting_year} is locked; restate the inventory instead of deleting it",
            )
        bindings.delete_inventory(session, inventory_id)

    return api
