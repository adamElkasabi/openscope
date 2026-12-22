"""Supplier HTTP effects: actor, attachment response and explicit route dependency assembly."""

import time
from collections.abc import Callable, Iterator
from urllib.parse import quote

from fastapi import Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from openscope.composition.suppliers import context as supplier_context
from openscope.composition.suppliers import evidence_context
from openscope.identity.domain.policies import digest
from openscope.infrastructure.files.evidence_effects import EvidenceBindings
from openscope.infrastructure.persistence.sqlalchemy import identity_actions
from openscope.infrastructure.persistence.sqlalchemy import models as db
from openscope.infrastructure.persistence.sqlalchemy import supplier_workflows as workflows
from openscope.infrastructure.persistence.sqlalchemy.database import Database
from openscope.infrastructure.system.settings import Settings
from openscope.interfaces.api.error_mapping import supplier_errors
from openscope.interfaces.api.routes.suppliers import SupplierBindings
from openscope.interfaces.api.workspace.composition import Workspace
from openscope.suppliers.application import evidence as evidence_cases


def actor(request: Request) -> str:
    """Project the authenticated email or original shared-mode actor."""
    return (request.state.user or {}).get("email", "shared-mode-user")  # type: ignore[no-any-return]


def download(row: db.SupplierEvidence, settings: Settings) -> Response:
    """Build the original private attachment response after evidence eligibility checks."""
    with supplier_errors():
        content = evidence_cases.download(row, EvidenceBindings(settings))
    return Response(
        content,
        media_type=row.media_type,
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(row.filename, safe='')}",
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "sandbox; default-src 'none'",
        },
    )


def route_bindings(
    database: Database,
    service: Workspace,
    get_session: Callable[..., Iterator[Session]],
    settings: Settings,
) -> SupplierBindings:
    """Temporary live old helper bindings; delete after Step13 consumer migration."""
    from openscope.interfaces.api.dependencies import supplier_portal

    return SupplierBindings(
        get_session,
        supplier_portal(
            database,
            throttle=lambda key, **kw: identity_actions.throttle(database, key, **kw),
            digest=lambda value: digest(value),
            clock=lambda: time.time(),
        ),
        lambda session: supplier_context(session, service, settings),
        lambda session: evidence_context(session, service, settings),
        lambda request: actor(request),
        lambda session, request_id: owned(session, request_id),
        lambda session, row, ids: attached(session, row, ids),
        lambda row: download(row, settings),
    )


def owned(session: Session, request_id: int) -> db.SupplierRequest:
    """Map the native missing failure only at the HTTP dependency boundary."""
    with supplier_errors():
        return workflows.owned(session, request_id)


def attached(
    session: Session, row: db.SupplierRequest, ids: list[str]
) -> list[db.SupplierEvidence]:
    """Map native attachment eligibility only at the HTTP boundary."""
    with supplier_errors():
        return workflows.attached(session, row, ids)
