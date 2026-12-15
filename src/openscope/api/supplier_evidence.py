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
from starlette.types import ASGIApp

from openscope.api import db
from openscope.api.identity_security import cipher
from openscope.api.supplier_errors import supplier_errors
from openscope.infrastructure.files import supplier_evidence as file_adapter
from openscope.infrastructure.files import supplier_scanner as scanner_adapter
from openscope.infrastructure.persistence.sqlalchemy import scanning
from openscope.infrastructure.system.settings import Settings
from openscope.interfaces.api.middleware.evidence import (
    EvidenceBodyLimit as NativeEvidenceBodyLimit,
)
from openscope.suppliers.domain.evidence_policy import FILE_COUNT_LIMIT as FILE_COUNT_LIMIT
from openscope.suppliers.domain.evidence_policy import FILE_LIMIT as FILE_LIMIT
from openscope.suppliers.domain.evidence_policy import REQUEST_LIMIT as REQUEST_LIMIT
from openscope.suppliers.domain.evidence_policy import TENANT_LIMIT as TENANT_LIMIT


class EvidenceBodyLimit(NativeEvidenceBodyLimit):
    """Temporary constructor bridge retaining the live historical file-limit patch seam."""

    def __init__(self, app: ASGIApp) -> None:
        """Delegate buffering to the native owner with a late-bound limit provider."""
        super().__init__(app, file_limit=lambda: FILE_LIMIT)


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
