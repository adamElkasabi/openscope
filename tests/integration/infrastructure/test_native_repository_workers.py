"""Exercise consumed native repositories/workers without API, SMTP, crypto or scanner imports."""

from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

import pytest
from sqlalchemy import event, select
from sqlalchemy.engine import Connection, RowMapping
from sqlalchemy.orm.exc import StaleDataError

from openscope.identity.application.models import FailureKind, IdentityFailure
from openscope.identity.domain.policies import digest
from openscope.infrastructure.persistence.sqlalchemy import identity_security, outbox, scanning
from openscope.infrastructure.persistence.sqlalchemy import models as db
from openscope.infrastructure.persistence.sqlalchemy.database import Database
from openscope.infrastructure.persistence.sqlalchemy.identity import IdentityRepository
from openscope.infrastructure.persistence.sqlalchemy.sessions import bind_tenant
from openscope.infrastructure.persistence.sqlalchemy.suppliers import (
    SupplierEvidenceRepository,
    attached_files,
    lineage_state,
    request,
)
from openscope.infrastructure.persistence.sqlalchemy.suppliers import event as supplier_event

NOW = 1800000000.0
CLOCK = SimpleNamespace(time=lambda: NOW)


@pytest.fixture
def database(tmp_path: Path) -> Iterator[Database]:
    value = Database(f"sqlite:///{tmp_path / 'native.db'}")
    try:
        yield value
    finally:
        value.engine.dispose()


def seed_request(database: Database, tenant: str = "tenant") -> int:
    with database.sessions() as session:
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
        return row.id


def test_borrowed_repository_closing_without_commit_rolls_back(database: Database) -> None:
    with database.sessions() as session:
        repo = IdentityRepository(session)
        repo.add_workspace("synthetic", "Synthetic")
        repo.flush()
        assert session.in_transaction()
    with database.sessions() as session:
        assert session.get(db.Workspace, "synthetic") is None


@pytest.mark.parametrize("tenant", ["tenant", "other"])
def test_supplier_request_and_attachment_reads_keep_tenant_isolation(
    database: Database, tenant: str
) -> None:
    request_id = seed_request(database)
    with database.sessions() as session:
        bind_tenant(session, tenant)
        assert (request(session, request_id) is not None) == (tenant == "tenant")
        assert len(attached_files(session, request_id, ["tenant"])) == (
            1 if tenant == "tenant" else 0
        )
        assert attached_files(session, request_id, []) == []
        assert lineage_state(session, 99) == (99, None)


def test_supplier_event_flushes_version_and_is_rolled_back_with_request(database: Database) -> None:
    request_id = seed_request(database)
    with database.sessions() as session:
        bind_tenant(session, "tenant")
        row = request(session, request_id)
        assert row is not None
        previous = row.version
        record = supplier_event(session, row, "synthetic", "synthetic", {})
        assert record.id is not None
        assert row.version == previous + 1
    with database.sessions() as session:
        bind_tenant(session, "tenant")
        row = request(session, request_id)
        assert row is not None and row.version == previous
        assert list(session.scalars(select(db.SupplierEvent))) == []


@pytest.mark.parametrize("kind", ["missing", "purpose", "used", "expired", "inactive", "valid"])
def test_action_native_failure_precedence_and_boundary(database: Database, kind: str) -> None:
    with database.sessions() as session:
        session.add(db.Workspace(id="tenant", name="Synthetic"))
        session.flush()
        session.add(
            db.User(
                id="u",
                tenant_id="tenant",
                email="u@example.test",
                password_hash="opaque",
                role="admin",
                email_verified=False,
                is_active=kind != "inactive",
            )
        )
        session.flush()
        if kind != "missing":
            identity_security.add_action(
                session,
                token_hash=digest("synthetic"),
                user_id="u",
                purpose="reset" if kind == "purpose" else "verify",
                expires_at=NOW if kind == "expired" else NOW + 1,
            )
            session.flush()
            if kind == "used":
                row = session.get(db.ActionToken, digest("synthetic"))
                assert row is not None
                row.used_at = NOW - 1
        session.commit()
        if kind == "valid":
            action, user = identity_security.action(session, "synthetic", "verify", clock=CLOCK)
            assert action.user_id == user.id == "u"
            assert action.used_at is None
        else:
            with pytest.raises(IdentityFailure) as caught:
                identity_security.action(session, "synthetic", "verify", clock=CLOCK)
            assert caught.value.kind == FailureKind.INVALID
            assert caught.value.detail == "Action link expired or unavailable"


def seed_mail(database: Database, *, expires_at: float = NOW + 100) -> int:
    request_id = seed_request(database)
    with database.sessions() as session:
        row = db.MailOutbox(
            recipient="s@example.test",
            subject="Synthetic",
            ciphertext="opaque",
            expires_at=expires_at,
            claimed_until=0,
            attempts=0,
            delivered_at=None,
            supplier_tenant_id="tenant",
            supplier_request_id=request_id,
        )
        session.add(row)
        session.commit()
        return row.id


def test_mail_commits_claim_before_io_and_reentrant_worker_cannot_claim(database: Database) -> None:
    mail_id = seed_mail(database)
    delivered: list[int] = []

    def send(row: RowMapping) -> None:
        with database.sessions() as session:
            mail = session.get(db.MailOutbox, mail_id)
            assert mail is not None and mail.attempts == 1 and mail.claimed_until == NOW + 120
            assert mail.ciphertext == "opaque" and mail.delivered_at is None
        assert outbox.deliver_mail(
            database, ready=lambda: None, send=send, clock=CLOCK, handled_errors=(OSError,)
        ) == {"sent": 0, "failed": 0}
        delivered.append(row["id"])

    assert outbox.deliver_mail(
        database, ready=lambda: None, send=send, clock=CLOCK, handled_errors=(OSError,)
    ) == {"sent": 1, "failed": 0}
    assert delivered == [mail_id]
    with database.sessions() as session:
        mail = session.get(db.MailOutbox, mail_id)
        assert mail is not None and mail.ciphertext == "" and mail.claimed_until == 0
        bind_tenant(session, "tenant")
        audit = session.scalar(select(db.SupplierEvent))
        assert audit is not None and audit.kind == "invitation.delivered"
        assert audit.data == {"mail_id": mail_id, "attempt": 1}


def test_mail_lost_cas_reads_row_but_does_not_send(database: Database) -> None:
    mail_id = seed_mail(database)

    def intervene(conn: Connection, clause: Any, *args: Any) -> None:
        if getattr(clause, "is_update", False) and "attempts" in str(clause):
            with database.engine.begin() as other:
                other.exec_driver_sql(
                    "UPDATE mail_outbox SET claimed_until=? WHERE id=?", (NOW + 120, mail_id)
                )

    event.listen(database.engine, "before_execute", intervene)
    try:
        sent: list[int] = []
        assert outbox.deliver_mail(
            database,
            ready=lambda: None,
            send=lambda row: sent.append(row["id"]),
            clock=CLOCK,
            handled_errors=(OSError,),
        ) == {"sent": 0, "failed": 0}
        assert sent == []
    finally:
        event.remove(database.engine, "before_execute", intervene)


@pytest.mark.parametrize("failure", [True, False])
def test_mail_state_and_audit_failure_share_transaction(database: Database, failure: bool) -> None:
    mail_id = seed_mail(database)

    def send(row: RowMapping) -> None:
        if failure:
            raise OSError("synthetic delivery failure")

    def broken_audit(conn: Connection, row: RowMapping, kind: str) -> None:
        outbox.supplier_mail_event(conn, row, kind)
        raise RuntimeError("synthetic audit failure")

    with pytest.raises(RuntimeError, match="audit failure"):
        outbox.deliver_mail(
            database,
            ready=lambda: None,
            send=send,
            clock=CLOCK,
            handled_errors=(OSError,),
            event=broken_audit,
        )
    with database.sessions() as session:
        mail = session.get(db.MailOutbox, mail_id)
        assert mail is not None and mail.claimed_until == NOW + 120 and mail.attempts == 1
        assert mail.delivered_at is None and mail.ciphertext == "opaque"
        bind_tenant(session, "tenant")
        assert list(session.scalars(select(db.SupplierEvent))) == []


@pytest.mark.parametrize("status", ["clean", "rejected", "scan_error"])
def test_scan_commits_lease_before_io_and_audits_same_versioned_row(
    database: Database, status: str
) -> None:
    seed_request(database)

    def decrypt(row: db.SupplierEvidence) -> bytes:
        with database.sessions() as session:
            bind_tenant(session, "tenant")
            claimed = session.get(db.SupplierEvidence, "tenant")
            assert claimed is not None and claimed.scan_attempts == 1
            assert claimed.claimed_until == NOW + 300
        return b"synthetic"

    result = scanning.scan_evidence(
        database,
        "tenant",
        scanner=Path("/synthetic"),
        decrypt=decrypt,
        scan=lambda *args: status,
        clock=CLOCK,
        handled_errors=(OSError,),
    )
    assert result == {key: int(key == status) for key in ["clean", "rejected", "scan_error"]}
    with database.sessions() as session:
        bind_tenant(session, "tenant")
        row = session.get(db.SupplierEvidence, "tenant")
        assert (
            row is not None and row.version == 3 and row.status == status and row.claimed_until == 0
        )
        record = session.scalar(select(db.SupplierEvent))
        assert (
            record is not None and record.data["attempt"] == 1 and record.data["status"] == status
        )


def test_scanner_retains_optimistic_guard_if_row_changes_during_scan(database: Database) -> None:
    seed_request(database)

    def race(*args: Any) -> str:
        with database.sessions() as session:
            bind_tenant(session, "tenant")
            row = session.get(db.SupplierEvidence, "tenant")
            assert row is not None
            row.status = "withdrawn"
            session.commit()
        return "clean"

    with pytest.raises(StaleDataError):
        scanning.scan_evidence(
            database,
            "tenant",
            scanner=Path("/synthetic"),
            decrypt=lambda row: b"s",
            scan=race,
            clock=CLOCK,
            handled_errors=(OSError,),
        )
    with database.sessions() as session:
        bind_tenant(session, "tenant")
        row = session.get(db.SupplierEvidence, "tenant")
        assert row is not None and row.status == "withdrawn" and row.scan_attempts == 1
        assert list(session.scalars(select(db.SupplierEvent))) == []


def test_scan_final_audit_failure_rolls_back_result_but_not_committed_claim(
    database: Database,
) -> None:
    seed_request(database)
    with (
        patch.object(db.SupplierEvent, "__init__", side_effect=RuntimeError("synthetic audit")),
        pytest.raises(RuntimeError, match="synthetic audit"),
    ):
        scanning.scan_evidence(
            database,
            "tenant",
            scanner=Path("/synthetic"),
            decrypt=lambda row: b"s",
            scan=lambda *args: "clean",
            clock=CLOCK,
            handled_errors=(OSError,),
        )
    with database.sessions() as session:
        bind_tenant(session, "tenant")
        row = session.get(db.SupplierEvidence, "tenant")
        assert row is not None and row.status == "quarantined"
        assert row.claimed_until == NOW + 300 and row.scan_attempts == 1
