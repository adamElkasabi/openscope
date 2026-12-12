"""Persistence: SQLAlchemy models.

Calculation results and classified lines are stored as JSON documents next to a few
indexed columns used for filtering. The library's Pydantic models remain the source of
truth for their shape, so the database never drifts from the engine.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    ForeignKey,
    LargeBinary,
    String,
    create_engine,
    event,
    inspect,
    select,
    text,
)
from sqlalchemy.engine import Engine
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    Session,
    mapped_column,
    relationship,
    sessionmaker,
    with_loader_criteria,
)


def _now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    type_annotation_map = {dict[str, Any]: JSON, list[Any]: JSON}


class TenantOwned:
    tenant_id: Mapped[str] = mapped_column(String(64), default="legacy", index=True)


class Inventory(TenantOwned, Base):
    __tablename__ = "inventories"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(default=_now)
    source: Mapped[str] = mapped_column(String(32))  # upload | demo | classification
    gwp_set: Mapped[str] = mapped_column(String(8))
    reporting_year: Mapped[int | None]
    summary: Mapped[dict[str, Any]]
    errors: Mapped[list[Any]]

    lines: Mapped[list[ResultLine]] = relationship(
        back_populates="inventory", cascade="all, delete-orphan", order_by="ResultLine.id"
    )


class ResultLine(TenantOwned, Base):
    __tablename__ = "result_lines"

    id: Mapped[int] = mapped_column(primary_key=True)
    inventory_id: Mapped[int] = mapped_column(
        ForeignKey("inventories.id", ondelete="CASCADE"), index=True
    )
    activity_id: Mapped[str] = mapped_column(String(200))
    scope: Mapped[int]
    co2e_kg: Mapped[float]
    activity: Mapped[dict[str, Any]]
    result: Mapped[dict[str, Any]]

    inventory: Mapped[Inventory] = relationship(back_populates="lines")


class ClassificationRun(TenantOwned, Base):
    __tablename__ = "classification_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(default=_now)
    threshold: Mapped[float]
    used_llm: Mapped[bool]
    llm_usage: Mapped[dict[str, Any]]

    lines: Mapped[list[RunLine]] = relationship(
        back_populates="run", cascade="all, delete-orphan", order_by="RunLine.id"
    )
    audit: Mapped[list[AuditEntry]] = relationship(
        back_populates="run", cascade="all, delete-orphan", order_by="AuditEntry.id"
    )


class RunLine(TenantOwned, Base):
    __tablename__ = "run_lines"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(
        ForeignKey("classification_runs.id", ondelete="CASCADE"), index=True
    )
    line_id: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(32), index=True)
    amount: Mapped[float]
    data: Mapped[dict[str, Any]]  # ClassifiedLine.model_dump(mode="json")

    run: Mapped[ClassificationRun] = relationship(back_populates="lines")


class AuditEntry(TenantOwned, Base):
    __tablename__ = "audit_entries"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(
        ForeignKey("classification_runs.id", ondelete="CASCADE"), index=True
    )
    line_id: Mapped[str] = mapped_column(String(200))
    timestamp: Mapped[str] = mapped_column(String(40))
    reviewer: Mapped[str] = mapped_column(String(200))
    action: Mapped[str] = mapped_column(String(32))
    before: Mapped[dict[str, Any]]
    after: Mapped[dict[str, Any]]
    note: Mapped[str] = mapped_column(String(2000), default="")

    run: Mapped[ClassificationRun] = relationship(back_populates="audit")


class SupplierMemoryRow(TenantOwned, Base):
    __tablename__ = "tenant_supplier_memory"

    tenant_id: Mapped[str] = mapped_column(String(64), primary_key=True, default="legacy")

    key: Mapped[str] = mapped_column(String(300), primary_key=True)
    data: Mapped[dict[str, Any]]


class Workspace(Base):
    __tablename__ = "workspaces"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(300))
    tenant_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"))
    role: Mapped[str] = mapped_column(String(20), default="admin")
    email_verified: Mapped[bool] = mapped_column(default=False)
    is_active: Mapped[bool] = mapped_column(default=True)
    mfa_ciphertext: Mapped[str | None] = mapped_column(String(500), nullable=True)
    mfa_last_step: Mapped[int] = mapped_column(default=-1)
    recovery_hashes: Mapped[list[Any]] = mapped_column(default=list)
    version: Mapped[int] = mapped_column(default=1)
    __mapper_args__ = {"version_id_col": version}


class LoginSession(Base):
    __tablename__ = "login_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    expires_at: Mapped[float]
    mfa_authenticated: Mapped[bool] = mapped_column(default=False)


class PortfolioRow(TenantOwned, Base):
    __tablename__ = "pcaf_portfolios"
    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(default=_now)
    data: Mapped[dict[str, Any]]
    result: Mapped[dict[str, Any]]


class PcafValuationLock(TenantOwned, Base):
    """First saved fallback property valuation, immutable through the application."""

    __tablename__ = "pcaf_valuation_locks"
    tenant_id: Mapped[str] = mapped_column(String(64), primary_key=True, default="legacy")
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    valuation: Mapped[dict[str, Any]]


class SupplierRequest(TenantOwned, Base):
    __tablename__ = "supplier_requests"
    id: Mapped[int] = mapped_column(primary_key=True)
    supplier: Mapped[str] = mapped_column(String(200))
    email: Mapped[str] = mapped_column(String(254))
    reporting_year: Mapped[int]
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[float]
    status: Mapped[str] = mapped_column(String(20), default="invited")
    submission: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    review: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    version: Mapped[int] = mapped_column(default=1)
    current_submission_id: Mapped[int | None] = mapped_column(nullable=True)
    delivery_mail_id: Mapped[int | None] = mapped_column(nullable=True)
    __mapper_args__ = {"version_id_col": version}


class SupplierEvent(TenantOwned, Base):
    __tablename__ = "supplier_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("supplier_requests.id"), index=True)
    kind: Mapped[str] = mapped_column(String(48))
    actor: Mapped[str] = mapped_column(String(254))
    occurred_at: Mapped[datetime] = mapped_column(default=_now)
    data: Mapped[dict[str, Any]]


class SupplierEvidence(TenantOwned, Base):
    __tablename__ = "supplier_evidence"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("supplier_requests.id"), index=True)
    filename: Mapped[str] = mapped_column(String(180))
    media_type: Mapped[str] = mapped_column(String(64))
    size_bytes: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64))
    ciphertext: Mapped[bytes] = mapped_column(LargeBinary)
    status: Mapped[str] = mapped_column(String(24), default="quarantined")
    scan_result: Mapped[str] = mapped_column(String(200), default="Not scanned")
    scan_attempts: Mapped[int] = mapped_column(default=0)
    claimed_until: Mapped[float] = mapped_column(default=0)
    created_at: Mapped[datetime] = mapped_column(default=_now)
    version: Mapped[int] = mapped_column(default=1)
    __mapper_args__ = {"version_id_col": version}


class SupplierQuota(TenantOwned, Base):
    __tablename__ = "supplier_quotas"
    tenant_id: Mapped[str] = mapped_column(String(64), primary_key=True, default="legacy")
    size_bytes: Mapped[int] = mapped_column(default=0)
    version: Mapped[int] = mapped_column(default=1)
    __mapper_args__ = {"version_id_col": version}


class SupplierInventoryState(TenantOwned, Base):
    __tablename__ = "supplier_inventory_states"
    tenant_id: Mapped[str] = mapped_column(String(64), primary_key=True, default="legacy")
    root_id: Mapped[int] = mapped_column(ForeignKey("inventories.id"), primary_key=True)
    head_id: Mapped[int] = mapped_column(ForeignKey("inventories.id"))
    allocations: Mapped[dict[str, Any]] = mapped_column(default=dict)
    version: Mapped[int] = mapped_column(default=1)
    __mapper_args__ = {"version_id_col": version}


class SupplierInventoryLink(TenantOwned, Base):
    __tablename__ = "supplier_inventory_links"
    inventory_id: Mapped[int] = mapped_column(ForeignKey("inventories.id"), primary_key=True)
    root_id: Mapped[int] = mapped_column(ForeignKey("inventories.id"))
    parent_id: Mapped[int] = mapped_column(ForeignKey("inventories.id"))
    event_id: Mapped[int] = mapped_column(ForeignKey("supplier_events.id"))


class ActionToken(Base):
    __tablename__ = "identity_action_tokens"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    purpose: Mapped[str] = mapped_column(String(32))
    expires_at: Mapped[float]
    used_at: Mapped[float | None]
    version: Mapped[int] = mapped_column(default=1)
    __mapper_args__ = {"version_id_col": version}


class MFAEnrollment(Base):
    __tablename__ = "mfa_enrollments"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    ciphertext: Mapped[str] = mapped_column(String(500))
    expires_at: Mapped[float]


class RateBucket(Base):
    __tablename__ = "auth_rate_buckets"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    count: Mapped[int]
    expires_at: Mapped[float] = mapped_column(index=True)


class MailOutbox(Base):
    __tablename__ = "mail_outbox"
    id: Mapped[int] = mapped_column(primary_key=True)
    recipient: Mapped[str] = mapped_column(String(254))
    subject: Mapped[str] = mapped_column(String(200))
    ciphertext: Mapped[str]
    expires_at: Mapped[float]
    claimed_until: Mapped[float] = mapped_column(default=0)
    attempts: Mapped[int] = mapped_column(default=0)
    delivered_at: Mapped[float | None]
    supplier_tenant_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    supplier_request_id: Mapped[int | None] = mapped_column(nullable=True)


class SecurityEvent(TenantOwned, Base):
    __tablename__ = "security_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    actor_id: Mapped[str] = mapped_column(String(64))
    event: Mapped[str] = mapped_column(String(64))
    occurred_at: Mapped[datetime] = mapped_column(default=_now)
    details: Mapped[dict[str, Any]] = mapped_column(default=dict)


class SupplierCapability(Base):
    """Minimal global resolver; no supplier names, emails, submissions or review data."""

    __tablename__ = "supplier_capabilities"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(64))
    request_id: Mapped[int] = mapped_column(ForeignKey("supplier_requests.id", ondelete="CASCADE"))


class TenantSession(Session):
    """Every request uses a fresh, single-tenant identity map."""


@event.listens_for(TenantSession, "do_orm_execute")
def _tenant_filter(state: Any) -> None:
    tenant = state.session.info.get("tenant_id", "legacy")
    if state.is_select:
        state.statement = state.statement.options(
            with_loader_criteria(
                TenantOwned, lambda cls: cls.tenant_id == tenant, include_aliases=True
            )
        )
    elif state.is_update or state.is_delete:
        raise RuntimeError("Bulk mutations are disabled; use tenant-filtered ORM objects")


@event.listens_for(TenantSession, "before_flush")
def _tenant_write(session: Session, *_: Any) -> None:
    tenant = session.info.get("tenant_id", "legacy")
    for obj in session.new | session.dirty | session.deleted:
        if isinstance(obj, (SupplierEvent, SupplierInventoryLink)) and obj not in session.new:
            raise ValueError("Supplier history and lineage are immutable")
        if isinstance(obj, PcafValuationLock) and obj not in session.new:
            raise ValueError("Frozen PCAF valuations cannot be mutated or deleted")
        if isinstance(obj, TenantOwned):
            if obj in session.new and obj.tenant_id is None:
                obj.tenant_id = tenant
            if obj.tenant_id != tenant:
                raise ValueError("Cross-tenant write blocked")


@event.listens_for(TenantSession, "after_begin")
def _postgres_scope(session: Session, _transaction: Any, connection: Any) -> None:
    if connection.dialect.name == "postgresql":
        connection.execute(
            text("SELECT set_config('openscope.tenant_id', :tenant, true)"),
            {"tenant": session.info.get("tenant_id", "legacy")},
        )


def bind_tenant(session: Session, tenant_id: str) -> None:
    """For authenticated identity/capability resolution ONLY, before any tenant data reads."""
    session.info["tenant_id"] = tenant_id
    if session.in_transaction() and session.get_bind().dialect.name == "postgresql":
        session.execute(
            text("SELECT set_config('openscope.tenant_id', :tenant, true)"), {"tenant": tenant_id}
        )


class Database:
    def __init__(self, url: str, *, initialize: bool = True) -> None:
        connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
        self.engine: Engine = create_engine(url, connect_args=connect_args)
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

    def session(self) -> Iterator[Session]:
        with self.sessions() as s:
            yield s


def _sqlite_fk_on(dbapi_conn: Any, _record: Any) -> None:
    cur = dbapi_conn.cursor()
    cur.execute("PRAGMA foreign_keys=ON")
    cur.close()
