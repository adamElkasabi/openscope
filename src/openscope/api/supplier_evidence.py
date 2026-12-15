"""Private encrypted evidence and fail-closed ClamAV-compatible scanning.

No public object URLs, no server fetch of supplier evidence URLs, no shell invocation.
A scan result is not independent assurance of the document or its accounting claims.
"""

from __future__ import annotations

import os as os
import secrets as secrets
import subprocess as subprocess
import tempfile as tempfile
import time
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from openscope.api import db
from openscope.api.identity_security import cipher
from openscope.api.settings import Settings
from openscope.api.supplier_errors import supplier_errors
from openscope.infrastructure.files import supplier_evidence as file_adapter
from openscope.infrastructure.files import supplier_scanner as scanner_adapter

FILE_LIMIT = 5 * 1024 * 1024
REQUEST_LIMIT = 25 * 1024 * 1024
TENANT_LIMIT = 100 * 1024 * 1024
FILE_COUNT_LIMIT = 10


class EvidenceBodyLimit:
    """Bound multipart bytes BEFORE Starlette parses/spools an untrusted body."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] != "http"
            or scope.get("method") != "POST"
            or scope.get("path") != "/api/supplier-portal/evidence"
        ):
            await self.app(scope, receive, send)
            return
        chunks: list[bytes] = []
        size = 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            size += len(chunk)
            if size > FILE_LIMIT + 65536:
                await JSONResponse(
                    {"detail": "Evidence upload exceeds 5 MiB plus multipart overhead"},
                    status_code=413,
                )(scope, receive, send)
                return
            chunks.append(chunk)
            if not message.get("more_body", False):
                break
        replayed = False

        async def replay() -> Message:
            nonlocal replayed
            if replayed:
                return await receive()
            replayed = True
            return {"type": "http.request", "body": b"".join(chunks), "more_body": False}

        await self.app(scope, replay, send)


def validate_file(filename: str, media_type: str, content: bytes) -> tuple[str, str]:
    with supplier_errors():
        return file_adapter.validate_file(filename, media_type, content, file_limit=FILE_LIMIT)


def evidence_out(row: db.SupplierEvidence) -> dict[str, Any]:
    return {
        "id": row.id,
        "filename": row.filename,
        "media_type": row.media_type,
        "size_bytes": row.size_bytes,
        "sha256": row.sha256,
        "status": row.status,
        "scan_result": row.scan_result,
        "created_at": row.created_at.isoformat(),
    }


def decrypt_file(row: db.SupplierEvidence, settings: Settings) -> bytes:
    with supplier_errors():
        return file_adapter.decrypt_file(row, cipher_factory=lambda: cipher(settings))


def scan_evidence(
    database: db.Database, settings: Settings, tenant_id: str, *, maximum: int = 20
) -> dict[str, int]:
    """Operator worker: supplied executable must implement ClamAV clamscan exit codes.

    0=clean, 1=infected, all errors/timeouts keep content unavailable. Each claim has a
    five-minute lease; file version guards worker races. No output/path/body is logged.
    """
    scanner = scanner_adapter.configured_scanner(settings.evidence_scanner)
    counts = {"clean": 0, "rejected": 0, "scan_error": 0}
    with database.sessions() as s:
        db.bind_tenant(s, tenant_id)
        ids = list(
            s.scalars(
                select(db.SupplierEvidence.id)
                .where(
                    db.SupplierEvidence.status.in_(["quarantined", "scan_error"]),
                    db.SupplierEvidence.claimed_until < time.time(),
                    db.SupplierEvidence.scan_attempts < 3,
                )
                .order_by(db.SupplierEvidence.created_at)
                .limit(maximum)
            )
        )
    for file_id in ids:
        with database.sessions() as s:
            db.bind_tenant(s, tenant_id)
            row = s.scalar(
                select(db.SupplierEvidence)
                .where(db.SupplierEvidence.id == file_id)
                .with_for_update()
            )
            if (
                row is None
                or row.status not in {"quarantined", "scan_error"}
                or row.claimed_until >= time.time()
                or row.scan_attempts >= 3
            ):
                continue
            row.claimed_until = time.time() + 300
            row.scan_attempts += 1
            s.commit()
            try:
                content = decrypt_file(row, settings)
                status = scanner_adapter.scan(scanner, row.filename, content)
            except (OSError, subprocess.TimeoutExpired, HTTPException):
                status = "scan_error"
            row.status, row.claimed_until = status, 0
            row.scan_result = {
                "clean": "Scanner completed: no malware detected",
                "rejected": "Scanner detected unsafe content",
                "scan_error": "Scan failed; content remains unavailable",
            }[status]
            s.add(
                db.SupplierEvent(
                    request_id=row.request_id,
                    kind="evidence.scanned",
                    actor="evidence-worker",
                    data={
                        "evidence_id": row.id,
                        "sha256": row.sha256,
                        "status": status,
                        "scanner": scanner.name,
                        "attempt": row.scan_attempts,
                    },
                )
            )
            s.commit()
            counts[status] += 1
    return counts
