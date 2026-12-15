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
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from openscope.api import db
from openscope.api.identity_security import cipher
from openscope.api.settings import Settings
from openscope.api.supplier_errors import supplier_errors
from openscope.infrastructure.files import supplier_evidence as file_adapter
from openscope.infrastructure.files import supplier_scanner as scanner_adapter
from openscope.infrastructure.persistence.sqlalchemy import scanning
from openscope.suppliers.domain.evidence_policy import FILE_COUNT_LIMIT as FILE_COUNT_LIMIT

FILE_LIMIT = 5 * 1024 * 1024
REQUEST_LIMIT = 25 * 1024 * 1024
TENANT_LIMIT = 100 * 1024 * 1024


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
    """Compose native leases and audit with live historical scanner/crypto seams."""
    scanner = scanner_adapter.configured_scanner(settings.evidence_scanner)
    return scanning.scan_evidence(
        database,
        tenant_id,
        scanner=scanner,
        decrypt=lambda row: decrypt_file(row, settings),
        scan=lambda executable, filename, content: scanner_adapter.scan(
            executable, filename, content
        ),
        clock=time,
        handled_errors=(OSError, subprocess.TimeoutExpired, HTTPException),
        maximum=maximum,
    )
