"""Classification HTTP routes; preserve original signatures, decorators and response semantics."""

from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Request,
    UploadFile,
)
from sqlalchemy.orm import Session

from openscope.interfaces.api.dependencies import WorkspaceBindings
from openscope.interfaces.api.schemas import classification as classification_schemas


def router(bindings: WorkspaceBindings) -> APIRouter:
    """Build this feature's routes over explicit existing service/session/effect bindings."""
    service = bindings.service
    SessionDep = Annotated[Session, Depends(bindings.get_session)]
    read_upload = bindings.read_upload
    api = APIRouter(prefix="/api")

    @api.get("/classification-runs", tags=["classification"])
    def list_runs(session: SessionDep) -> list[classification_schemas.RunOut]:
        rows = bindings.classification_listing(session)
        return [service.classification.run_out(session, r) for r in rows]

    @api.post("/classification-runs", status_code=201, tags=["classification"])
    async def create_run(
        session: SessionDep,
        file: Annotated[UploadFile, File(description="Ledger CSV export")],
        name: Annotated[str, Form(min_length=1, max_length=200)],
        threshold: Annotated[float, Form(ge=0, le=1)] = 0.85,
        use_llm: Annotated[bool, Form()] = False,
        currency: Annotated[str | None, Form(max_length=3)] = None,
    ) -> classification_schemas.RunOut:
        content = await read_upload(file)
        run = service.classification.create_run(
            session, content, name=name, threshold=threshold, use_llm=use_llm, currency=currency
        )
        return service.classification.run_out(session, run)

    @api.get("/classification-runs/{run_id}", tags=["classification"])
    def get_run(run_id: int, session: SessionDep) -> classification_schemas.RunOut:
        return service.classification.run_out(
            session, service.classification.get_run(session, run_id)
        )

    @api.get("/classification-runs/{run_id}/lines", tags=["classification"])
    def run_lines(
        run_id: int,
        session: SessionDep,
        status: str | None = None,
    ) -> list[classification_schemas.RunLineOut]:
        run = service.classification.get_run(session, run_id)
        rows = [r for r in run.lines if status is None or r.status == status]
        rows.sort(key=lambda r: -abs(r.amount))
        return [service.classification.run_line_out(r) for r in rows]

    @api.post("/classification-runs/{run_id}/lines/{line_id}/review", tags=["classification"])
    def review_line(
        run_id: int,
        line_id: str,
        body: classification_schemas.ReviewIn,
        session: SessionDep,
        request: Request,
    ) -> classification_schemas.RunLineOut:
        run = service.classification.get_run(session, run_id)
        if request.state.user is not None:
            body = body.model_copy(update={"reviewer": request.state.user["email"]})
        return service.classification.run_line_out(
            service.classification.review_line(session, run, line_id, body)
        )

    @api.get("/classification-runs/{run_id}/audit", tags=["classification"])
    def run_audit(run_id: int, session: SessionDep) -> list[classification_schemas.AuditOut]:
        run = service.classification.get_run(session, run_id)
        return [
            classification_schemas.AuditOut(
                id=a.id,
                line_id=a.line_id,
                timestamp=a.timestamp,
                reviewer=a.reviewer,
                action=a.action,
                before=a.before,
                after=a.after,
                note=a.note,
            )
            for a in reversed(run.audit)
        ]

    @api.post("/classification-runs/{run_id}/export", status_code=201, tags=["classification"])
    def export_run(
        run_id: int, body: classification_schemas.ExportIn, session: SessionDep
    ) -> classification_schemas.ExportOut:
        return service.classification.export_run(
            session, service.classification.get_run(session, run_id), body
        )

    return api
