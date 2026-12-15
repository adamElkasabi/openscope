"""Native evidence lease/version/audit worker; file IO is injected, not imported from API."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from sqlalchemy import select

from openscope.identity.domain.ports import Clock
from openscope.infrastructure.persistence.sqlalchemy import models as db
from openscope.infrastructure.persistence.sqlalchemy.database import Database
from openscope.infrastructure.persistence.sqlalchemy.sessions import bind_tenant


def scan_evidence(
    database: Database,
    tenant_id: str,
    *,
    scanner: Path,
    decrypt: Callable[[db.SupplierEvidence], bytes],
    scan: Callable[[Path, str, bytes], str],
    clock: Clock,
    handled_errors: tuple[type[Exception], ...],
    maximum: int = 20,
) -> dict[str, int]:
    """Operator worker: supplied executable must implement ClamAV clamscan exit codes.

    0=clean, 1=infected, all errors/timeouts keep content unavailable. Each claim has a
    five-minute lease; file version guards worker races. No output/path/body is logged.
    """
    counts = {"clean": 0, "rejected": 0, "scan_error": 0}
    with database.sessions() as s:
        bind_tenant(s, tenant_id)
        ids = list(
            s.scalars(
                select(db.SupplierEvidence.id)
                .where(
                    db.SupplierEvidence.status.in_(["quarantined", "scan_error"]),
                    db.SupplierEvidence.claimed_until < clock.time(),
                    db.SupplierEvidence.scan_attempts < 3,
                )
                .order_by(db.SupplierEvidence.created_at)
                .limit(maximum)
            )
        )
    for file_id in ids:
        with database.sessions() as s:
            bind_tenant(s, tenant_id)
            row = s.scalar(
                select(db.SupplierEvidence)
                .where(db.SupplierEvidence.id == file_id)
                .with_for_update()
            )
            if (
                row is None
                or row.status not in {"quarantined", "scan_error"}
                or row.claimed_until >= clock.time()
                or row.scan_attempts >= 3
            ):
                continue
            row.claimed_until = clock.time() + 300
            row.scan_attempts += 1
            s.commit()
            try:
                content = decrypt(row)
                status = scan(scanner, row.filename, content)
            except handled_errors:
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
