"""Engine/session lifecycle and existing additive initialization; no implicit commit-on-return."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from sqlalchemy import create_engine, event, inspect, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from openscope.infrastructure.persistence.sqlalchemy.models import (
    Base,
    SupplierEvent,
    SupplierRequest,
    Workspace,
)
from openscope.infrastructure.persistence.sqlalchemy.sessions import TenantSession, bind_tenant


class Database:
    """Own engines and fresh tenant sessions without adding transaction policy."""

    def __init__(self, url: str, *, initialize: bool = True) -> None:
        """Preserve engine construction, session options and additive initialization order."""
        connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
        self.engine: Engine = create_engine(url, connect_args=connect_args)
        try:
            if url.startswith("sqlite"):
                event.listen(self.engine, "connect", _sqlite_fk_on)
            self.sessions = sessionmaker(self.engine, class_=TenantSession, expire_on_commit=False)
            if not initialize:
                return
            # Additive migration: historical data remains in the unowned legacy workspace.
            with self.engine.begin() as conn:
                inspector = inspect(conn)
                tables = inspector.get_table_names()
                for table in (
                    "inventories",
                    "result_lines",
                    "classification_runs",
                    "run_lines",
                    "audit_entries",
                ):
                    if table in tables and "tenant_id" not in {
                        c["name"] for c in inspector.get_columns(table)
                    }:
                        conn.execute(
                            text(
                                f"ALTER TABLE {table} ADD COLUMN tenant_id "
                                "VARCHAR(64) NOT NULL DEFAULT 'legacy'"
                            )
                        )
            with self.engine.begin() as conn:
                inspector = inspect(conn)
                for table, columns in {
                    "users": {
                        "email_verified": "BOOLEAN NOT NULL DEFAULT false",
                        "is_active": "BOOLEAN NOT NULL DEFAULT true",
                        "mfa_ciphertext": "VARCHAR(500)",
                        "mfa_last_step": "INTEGER NOT NULL DEFAULT -1",
                        "recovery_hashes": "JSON NOT NULL DEFAULT '[]'",
                        "version": "INTEGER NOT NULL DEFAULT 1",
                    },
                    "login_sessions": {"mfa_authenticated": "BOOLEAN NOT NULL DEFAULT false"},
                    "mail_outbox": {
                        "supplier_tenant_id": "VARCHAR(64)",
                        "supplier_request_id": "INTEGER",
                    },
                    "inventories": {"created_by": "VARCHAR(200) NOT NULL DEFAULT ''"},
                    "result_lines": {"evidence": "JSON"},
                    "supplier_requests": {
                        "version": "INTEGER NOT NULL DEFAULT 1",
                        "current_submission_id": "INTEGER",
                        "delivery_mail_id": "INTEGER",
                    },
                }.items():
                    if table not in inspector.get_table_names():
                        continue
                    existing = {c["name"] for c in inspector.get_columns(table)}
                    for name, ddl in columns.items():
                        if name not in existing:
                            conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))
            Base.metadata.create_all(self.engine)
            with self.engine.begin() as conn:
                if "supplier_memory" in inspect(conn).get_table_names():
                    conn.execute(
                        text(
                            "INSERT INTO tenant_supplier_memory (tenant_id, key, data) "
                            "SELECT 'legacy', key, data FROM supplier_memory "
                            "WHERE NOT EXISTS (SELECT 1 FROM tenant_supplier_memory t "
                            "WHERE t.tenant_id='legacy' AND t.key=supplier_memory.key)"
                        )
                    )

            with self.engine.begin() as conn:
                conn.execute(
                    text(
                        "INSERT INTO supplier_capabilities (token_hash, tenant_id, request_id) "
                        "SELECT token_hash, tenant_id, id FROM supplier_requests r "
                        "WHERE NOT EXISTS (SELECT 1 FROM supplier_capabilities c "
                        "WHERE c.token_hash=r.token_hash)"
                    )
                )

            if url.startswith("sqlite"):
                self.backfill_supplier_history()
        except BaseException:
            self.close()
            raise

    def backfill_supplier_history(self) -> None:
        """Transcribe legacy current state once; never invent earlier overwritten revisions.

        Called by controlled migration (and additive SQLite initialization). Original
        timestamps/claims remain in payloads; event actor explicitly identifies import.
        """
        with self.sessions() as identities:
            tenants = {"legacy", *identities.scalars(select(Workspace.id))}
        for tenant in tenants:
            with self.sessions() as session:
                bind_tenant(session, tenant)
                for row in session.scalars(
                    select(SupplierRequest).where(
                        SupplierRequest.current_submission_id.is_(None),
                        SupplierRequest.submission.is_not(None),
                    )
                ):
                    data = dict(row.submission or {})
                    data["period_basis"] = "request-year-legacy"
                    data["history_import"] = "Only the surviving legacy snapshot was available"
                    record = SupplierEvent(
                        request_id=row.id, kind="submission", actor="legacy-import", data=data
                    )
                    session.add(record)
                    session.flush()
                    row.current_submission_id = record.id
                    if row.review:
                        session.add(
                            SupplierEvent(
                                request_id=row.id,
                                kind="review.imported",
                                actor="legacy-import",
                                data=dict(row.review),
                            )
                        )
                session.commit()

    def close(self) -> None:
        """Dispose owned pooled connections after callers have closed their sessions."""
        self.engine.dispose()

    def __enter__(self) -> Database:
        """Return this explicitly owned database for command-line and harness lifetimes."""
        return self

    def __exit__(self, *_exc: object) -> None:
        """Dispose the owned engine on normal completion or exception."""
        self.close()

    def session(self) -> Iterator[Session]:
        """Yield a fresh session; close rolls back uncommitted work, never auto-commits."""
        with self.sessions() as s:
            yield s


def _sqlite_fk_on(dbapi_conn: Any, _record: Any) -> None:  # noqa: ANN401 - Preserve existing SQLAlchemy callback signatures.
    """Retain the original sqlite fk on operation."""
    cur = dbapi_conn.cursor()
    cur.execute("PRAGMA foreign_keys=ON")
    cur.close()
