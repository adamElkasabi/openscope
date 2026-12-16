"""Tenant/session, upload and supplier-capability dependencies with explicit effects."""

from collections.abc import Awaitable, Callable, Iterator, Sequence
from dataclasses import dataclass
from typing import Annotated, Protocol

from fastapi import Header, HTTPException, Request, UploadFile
from sqlalchemy.orm import Session

from openscope.infrastructure.persistence.sqlalchemy import models as db
from openscope.infrastructure.persistence.sqlalchemy.database import Database
from openscope.infrastructure.persistence.sqlalchemy.sessions import bind_tenant
from openscope.interfaces.api.workspace_contract import WorkspaceService


class WorkspaceSettings(Protocol):
    """Only the live demo flag consumed by route decisions."""

    public_demo: bool


@dataclass(frozen=True)
class WorkspaceBindings:
    """Caller-scoped route effects; no second service, transaction or retention policy."""

    service: WorkspaceService
    settings: WorkspaceSettings
    get_session: Callable[..., Iterator[Session]]
    read_upload: Callable[[UploadFile], Awaitable[bytes]]
    inventory_listing: Callable[[Session], Sequence[db.Inventory]]
    classification_listing: Callable[[Session], Sequence[db.ClassificationRun]]
    inventory_protected: Callable[[Session, int], bool]
    delete_inventory: Callable[[Session, int], None]


MAX_UPLOAD_BYTES = 10 * 1024 * 1024
DEMO_MAX_UPLOAD_BYTES = 1 * 1024 * 1024


def session_dependency(database: Database) -> Callable[[Request], Iterator[Session]]:
    """Create the original noncommitting tenant-bound generator for one application."""

    def get_session(request: Request) -> Iterator[Session]:
        with database.sessions() as session:
            session.info["tenant_id"] = request.state.tenant_id
            yield session

    return get_session


def upload_reader(max_upload: int) -> Callable[[UploadFile], Awaitable[bytes]]:
    """Snapshot the same per-app size bound and read at most bound plus one byte."""

    async def read_upload(file: UploadFile) -> bytes:
        content = await file.read(max_upload + 1)
        if len(content) > max_upload:
            raise HTTPException(413, f"File too large (max {max_upload // (1024 * 1024)} MB)")
        return content

    return read_upload


def supplier_portal(
    database: Database,
    *,
    throttle: Callable[..., bool],
    digest: Callable[[str], str],
    clock: Callable[[], float],
) -> Callable[..., Iterator[tuple[Session, db.SupplierRequest]]]:
    """Keep capability authentication, throttling, binding and yield inside their original scope."""

    def portal_session(
        request: Request, authorization: Annotated[str | None, Header()] = None
    ) -> Iterator[tuple[Session, db.SupplierRequest]]:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(401, "Supplier invitation token required")
        token = authorization[7:]
        if not token or len(token) > 128:
            raise HTTPException(404, "Invitation unavailable")
        ip = request.client.host if request.client else "unknown"
        if not throttle(f"supplier-ip:{ip}", limit=240) or not throttle(
            f"supplier-token:{digest(token)}", limit=120
        ):
            raise HTTPException(
                429, "Supplier request limit reached", headers={"Retry-After": "600"}
            )
        with database.sessions() as s:
            capability = s.get(db.SupplierCapability, digest(token))
            if capability is None:
                raise HTTPException(404, "Invitation expired, revoked or invalid")
            bind_tenant(s, capability.tenant_id)
            row = s.get(db.SupplierRequest, capability.request_id)
            if row is None or row.status == "revoked" or row.expires_at <= clock():
                raise HTTPException(404, "Invitation expired, revoked or invalid")
            yield s, row

    return portal_session
