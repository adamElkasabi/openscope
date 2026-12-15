"""Existing supplier submissions workflows; caller-scoped transactions and explicit effects."""

from __future__ import annotations

import copy
from collections.abc import Callable
from datetime import date
from typing import Any

from openscope.suppliers.application import commands
from openscope.suppliers.application.models import (
    SupplierContext,
    SupplierFailure,
    SupplierFailureKind,
)
from openscope.suppliers.application.ports import SupplierRequest


def review(
    deps: SupplierContext, request_id: int, body: commands.Review, actor: Callable[[], str]
) -> dict[str, Any]:
    """Run the existing review use case without implicit transaction effects."""
    row = deps.store.owned(request_id)
    if row.status != "submitted":
        raise SupplierFailure(
            SupplierFailureKind.CONFLICT, "Only submitted requests can be reviewed"
        )
    if body.expected_version is not None and body.expected_version != row.version:
        raise SupplierFailure(
            SupplierFailureKind.CONFLICT, "Submission changed; refresh before reviewing"
        )
    if body.submission_id is not None and body.submission_id != row.current_submission_id:
        raise SupplierFailure(
            SupplierFailureKind.CONFLICT, "Review refers to a different submission revision"
        )
    if (
        row.submission
        and row.submission.get("period_basis") == "explicit"
        and (body.submission_id is None or body.expected_version is None)
    ):
        raise SupplierFailure(
            SupplierFailureKind.INVALID,
            "Review must identify the displayed submission and request version",
        )
    row.status = body.decision
    row.review = {
        "decision": body.decision,
        "note": body.note,
        "reviewer": actor(),
        "submission_id": row.current_submission_id,
        "timestamp": deps.timestamps.now(),
    }
    deps.store.event(row, "review", actor(), copy.deepcopy(row.review))
    deps.store.commit()
    return deps.store.project(row)


def portal_get(deps: SupplierContext, row: SupplierRequest) -> dict[str, Any]:
    """Run the existing portal get use case without implicit transaction effects."""
    return {
        "supplier": row.supplier,
        "reporting_year": row.reporting_year,
        "status": row.status,
        "submission": row.submission,
        "feedback": row.review.get("note") if row.review else None,
        "evidence": [deps.store.evidence_out(e) for e in deps.store.evidence(row.id)],
    }


def submit(
    deps: SupplierContext, row: SupplierRequest, body: commands.Submission
) -> dict[str, Any]:
    """Run the existing portal submit use case without implicit transaction effects."""
    deps.store.editable(row)
    files = deps.store.attached(row, body.evidence_ids)
    if any(f.status != "clean" for f in files):
        raise SupplierFailure(
            SupplierFailureKind.CONFLICT,
            "Evidence must complete a clean malware scan before submission",
        )
    start, end = (date(row.reporting_year, 1, 1), date(row.reporting_year, 12, 31))
    if body.period_start and (body.period_start != start or body.period_end != end):
        raise SupplierFailure(
            SupplierFailureKind.INVALID, "Submission period must match the requested calendar year"
        )
    data = dict(body.payload)
    data.update(
        submitted_at=deps.timestamps.now(),
        period_start=(body.period_start or start).isoformat(),
        period_end=(body.period_end or end).isoformat(),
        period_basis="explicit" if body.period_start else "request-year-legacy",
        evidence=[{"id": f.id, "sha256": f.sha256, "filename": f.filename} for f in files],
    )
    record = deps.store.event(row, "submission", "supplier-capability", data)
    row.submission, row.status, row.current_submission_id = (data, "submitted", record.id)
    row.review = None
    deps.store.commit()
    return {"status": "submitted", "submission_id": record.id}
