"""Real non-owner PostgreSQL worker leases/audit RLS, reusing the existing isolated fixture."""

import os
import secrets
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import select, text
from sqlalchemy.engine import RowMapping

from openscope.infrastructure.persistence.sqlalchemy import models as db
from openscope.infrastructure.persistence.sqlalchemy import outbox, scanning
from openscope.infrastructure.persistence.sqlalchemy.sessions import bind_tenant
from openscope.infrastructure.persistence.sqlalchemy.suppliers import SupplierEvidenceRepository
from tests.support.builders.postgres_isolation.postgres import postgres as postgres
from tests.support.contracts.types import PostgresSetup

pytestmark = pytest.mark.skipif(
    not os.environ.get("OPENSCOPE_TEST_POSTGRES_OWNER"),
    reason="Isolated PostgreSQL test server not configured",
)
NOW = 1800000000.0
CLOCK = SimpleNamespace(time=lambda: NOW)


@pytest.mark.parametrize(
    "worker,outcome",
    [("mail", "success"), ("mail", "failure"), ("scanner", "success"), ("scanner", "failure")],
)
def test_native_workers_commit_leases_and_keep_audit_rls_on_real_postgres(
    postgres: PostgresSetup,
    worker: str,
    outcome: str,
) -> None:
    runtime, _, _ = postgres
    tenant = "worker-" + secrets.token_hex(8)
    with runtime.sessions() as session:
        bind_tenant(session, tenant)
        repo = SupplierEvidenceRepository(session)
        row = repo.add_request(
            supplier="Synthetic",
            email="s@example.test",
            reporting_year=2025,
            token_hash=tenant,
            expires_at=NOW + 100,
            status="invited",
        )
        repo.flush()
        if worker == "mail":
            mail = repo.add_mail(
                recipient=row.email,
                subject="Synthetic",
                supplier_tenant_id=tenant,
                supplier_request_id=row.id,
                ciphertext="opaque",
                expires_at=NOW + 100,
                claimed_until=0,
                attempts=0,
                delivered_at=None,
            )
            repo.flush()
            mail_id = mail.id
        else:
            repo.add_evidence(
                id=tenant,
                request_id=row.id,
                filename="synthetic.pdf",
                media_type="application/pdf",
                size_bytes=1,
                sha256="0" * 64,
                ciphertext=b"opaque",
                status="quarantined",
                scan_result="Not scanned",
            )
        repo.commit()
    if worker == "mail":

        def send(row: RowMapping) -> None:
            with runtime.sessions() as session:
                mail_row = session.get(db.MailOutbox, mail_id)
                assert mail_row is not None and mail_row.claimed_until == NOW + 120
                assert mail_row.attempts == 1 and mail_row.delivered_at is None
            if outcome == "failure":
                raise OSError("synthetic")

        counts = outbox.deliver_mail(
            runtime, ready=lambda: None, send=send, clock=CLOCK, handled_errors=(OSError,)
        )
        assert counts == {"sent": int(outcome == "success"), "failed": int(outcome == "failure")}
        expected = "invitation.delivered" if outcome == "success" else "invitation.delivery_failed"
    else:

        def decrypt(file: db.SupplierEvidence) -> bytes:
            with runtime.sessions() as session:
                bind_tenant(session, tenant)
                claimed = session.get(db.SupplierEvidence, tenant)
                assert claimed is not None and claimed.scan_attempts == 1
                assert claimed.claimed_until == NOW + 300
            if outcome == "failure":
                raise OSError("synthetic")
            return b"synthetic"

        result = scanning.scan_evidence(
            runtime,
            tenant,
            scanner=Path("/synthetic"),
            decrypt=decrypt,
            scan=lambda *args: "clean",
            clock=CLOCK,
            handled_errors=(OSError,),
        )
        assert result == {
            "clean": int(outcome == "success"),
            "rejected": 0,
            "scan_error": int(outcome == "failure"),
        }
        expected = "evidence.scanned"
    for scoped_tenant in [tenant, "unrelated-worker-tenant"]:
        with runtime.sessions() as session:
            bind_tenant(session, scoped_tenant)
            # Deliberately raw, no ORM criteria or explicit tenant predicate.
            records = session.execute(text("SELECT kind FROM supplier_events")).scalars().all()
            assert records == ([expected] if scoped_tenant == tenant else [])
    with runtime.engine.connect() as conn:
        assert list(conn.execute(select(db.SupplierEvent.id))) == []
