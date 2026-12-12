"""Private encrypted evidence and fail-closed ClamAV-compatible scanning.

No public object URLs, no server fetch of supplier evidence URLs, no shell invocation.
A scan result is not independent assurance of the document or its accounting claims.
"""

from __future__ import annotations

import hashlib
import os
import secrets
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

from cryptography.fernet import InvalidToken
from fastapi import HTTPException
from sqlalchemy import select
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from openscope.api import db
from openscope.api.identity_security import cipher
from openscope.api.settings import Settings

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
    if not content or len(content) > FILE_LIMIT:
        raise HTTPException(413, "Evidence must contain 1 byte to 5 MiB")
    if (
        not filename
        or len(filename) > 180
        or any(c in filename for c in '/\\<>:"|?*')
        or any(ord(c) < 32 or ord(c) == 127 for c in filename)
        or filename.startswith(".")
        or filename.endswith((".", " "))
    ):
        raise HTTPException(422, "Use a simple filename without paths or control characters")
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf" and media_type == "application/pdf":
        if not content.startswith(b"%PDF-") or b"%%EOF" not in content[-1024:]:
            raise HTTPException(422, "PDF signature/end marker does not match")
    elif suffix == ".txt" and media_type == "text/plain":
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise HTTPException(422, "Text evidence must be UTF-8") from None
        if any(
            not c.isprintable() and c not in "\n\r\t" for c in text
        ) or text.lstrip().lower().startswith(("<!doctype", "<html", "<svg", "<script", "%pdf-")):
            raise HTTPException(
                422, "Active markup, disguised PDF or binary content is not text evidence"
            )
    else:
        raise HTTPException(
            415, "Only PDF (.pdf/application/pdf) and UTF-8 text (.txt/text/plain) supported"
        )
    return filename, media_type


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
    try:
        content = cipher(settings).decrypt(row.ciphertext)
    except InvalidToken:
        raise HTTPException(503, "Evidence cannot be decrypted") from None
    if len(content) != row.size_bytes or hashlib.sha256(content).hexdigest() != row.sha256:
        raise HTTPException(409, "Evidence integrity check failed")
    return content


def scan_evidence(
    database: db.Database, settings: Settings, tenant_id: str, *, maximum: int = 20
) -> dict[str, int]:
    """Operator worker: supplied executable must implement ClamAV clamscan exit codes.

    0=clean, 1=infected, all errors/timeouts keep content unavailable. Each claim has a
    five-minute lease; file version guards worker races. No output/path/body is logged.
    """
    scanner = Path(settings.evidence_scanner or "")
    if not scanner.is_absolute() or not scanner.is_file() or not os.access(scanner, os.X_OK):
        raise ValueError("Configure an absolute executable OPENSCOPE_EVIDENCE_SCANNER (clamscan)")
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
                with tempfile.TemporaryDirectory(prefix="openscope-evidence-") as directory:
                    path = Path(directory) / (secrets.token_hex(16) + Path(row.filename).suffix)
                    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                    with os.fdopen(fd, "wb") as output:
                        output.write(content)
                    result = subprocess.run(
                        [str(scanner), "--no-summary", "--", str(path)],
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        timeout=45,
                        check=False,
                    )
                status = {0: "clean", 1: "rejected"}.get(result.returncode, "scan_error")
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
