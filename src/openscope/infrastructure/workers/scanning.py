"""Trusted evidence worker: native lease/audit, fail-closed scanner and encrypted bytes."""

import subprocess
import time

from openscope.infrastructure.files import evidence_effects
from openscope.infrastructure.files import supplier_scanner as scanner_adapter
from openscope.infrastructure.persistence.sqlalchemy import scanning
from openscope.infrastructure.persistence.sqlalchemy.database import Database
from openscope.infrastructure.system.settings import Settings
from openscope.suppliers.application.models import SupplierFailure


def scan_evidence(
    database: Database, settings: Settings, tenant_id: str, *, maximum: int = 20
) -> dict[str, int]:
    """Compose native leases and audit with live historical scanner/crypto seams."""
    scanner = scanner_adapter.configured_scanner(settings.evidence_scanner)
    return scanning.scan_evidence(
        database,
        tenant_id,
        scanner=scanner,
        decrypt=lambda row: evidence_effects.decrypt_file(row, settings),
        scan=lambda executable, filename, content: scanner_adapter.scan(
            executable, filename, content
        ),
        clock=time,
        handled_errors=(OSError, subprocess.TimeoutExpired, SupplierFailure),
        maximum=maximum,
    )
