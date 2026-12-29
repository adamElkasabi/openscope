"""Canonical existing mapped schema; column/table identities and historical JSON stay unchanged."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, ForeignKey, LargeBinary, String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _now() -> datetime:
    """Retain the original now operation."""
    return datetime.now(UTC)


class Base(DeclarativeBase):
    """One declarative registry and metadata graph for every existing mapped table."""

    type_annotation_map = {dict[str, Any]: JSON, list[Any]: JSON}


class TenantOwned:
    """Existing tenant discriminator shared by tenant-scoped mapped tables."""

    tenant_id: Mapped[str] = mapped_column(String(64), default="legacy", index=True)


class Inventory(TenantOwned, Base):
    """Persist the existing Inventory mapping."""

    __tablename__ = "inventories"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(default=_now)
    source: Mapped[str] = mapped_column(String(32))  # upload | demo | classification
    gwp_set: Mapped[str] = mapped_column(String(8))
    reporting_year: Mapped[int | None]
    summary: Mapped[dict[str, Any]]
    errors: Mapped[list[Any]]
    # operator who prepared the inventory; empty for shared deployments and imports
    created_by: Mapped[str] = mapped_column(String(200), default="")

    lines: Mapped[list[ResultLine]] = relationship(
        back_populates="inventory", cascade="all, delete-orphan", order_by="ResultLine.id"
    )


class ResultLine(TenantOwned, Base):
    """Persist the existing ResultLine mapping."""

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
    # per-figure provenance: factor dataset, canonical record digest, methodology version
    evidence: Mapped[dict[str, Any] | None]

    inventory: Mapped[Inventory] = relationship(back_populates="lines")


class ClassificationRun(TenantOwned, Base):
    """Persist the existing ClassificationRun mapping."""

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
    """Persist the existing RunLine mapping."""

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
    """Persist the existing AuditEntry mapping."""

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
    """Persist the existing SupplierMemoryRow mapping."""

    __tablename__ = "tenant_supplier_memory"

    tenant_id: Mapped[str] = mapped_column(String(64), primary_key=True, default="legacy")

    key: Mapped[str] = mapped_column(String(300), primary_key=True)
    data: Mapped[dict[str, Any]]


class Workspace(Base):
    """Persist the existing Workspace mapping."""

    __tablename__ = "workspaces"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))


class User(Base):
    """Persist the existing User mapping."""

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
    """Persist the existing LoginSession mapping."""

    __tablename__ = "login_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    expires_at: Mapped[float]
    mfa_authenticated: Mapped[bool] = mapped_column(default=False)


class PortfolioRow(TenantOwned, Base):
    """Persist the existing PortfolioRow mapping."""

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
    """Persist the existing SupplierRequest mapping."""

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
    """Persist the existing SupplierEvent mapping."""

    __tablename__ = "supplier_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("supplier_requests.id"), index=True)
    kind: Mapped[str] = mapped_column(String(48))
    actor: Mapped[str] = mapped_column(String(254))
    occurred_at: Mapped[datetime] = mapped_column(default=_now)
    data: Mapped[dict[str, Any]]


class SupplierEvidence(TenantOwned, Base):
    """Persist the existing SupplierEvidence mapping."""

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
    """Persist the existing SupplierQuota mapping."""

    __tablename__ = "supplier_quotas"
    tenant_id: Mapped[str] = mapped_column(String(64), primary_key=True, default="legacy")
    size_bytes: Mapped[int] = mapped_column(default=0)
    version: Mapped[int] = mapped_column(default=1)
    __mapper_args__ = {"version_id_col": version}


class SupplierInventoryState(TenantOwned, Base):
    """Persist the existing SupplierInventoryState mapping."""

    __tablename__ = "supplier_inventory_states"
    tenant_id: Mapped[str] = mapped_column(String(64), primary_key=True, default="legacy")
    root_id: Mapped[int] = mapped_column(ForeignKey("inventories.id"), primary_key=True)
    head_id: Mapped[int] = mapped_column(ForeignKey("inventories.id"))
    allocations: Mapped[dict[str, Any]] = mapped_column(default=dict)
    version: Mapped[int] = mapped_column(default=1)
    __mapper_args__ = {"version_id_col": version}


class SupplierInventoryLink(TenantOwned, Base):
    """Persist the existing SupplierInventoryLink mapping."""

    __tablename__ = "supplier_inventory_links"
    inventory_id: Mapped[int] = mapped_column(ForeignKey("inventories.id"), primary_key=True)
    root_id: Mapped[int] = mapped_column(ForeignKey("inventories.id"))
    parent_id: Mapped[int] = mapped_column(ForeignKey("inventories.id"))
    event_id: Mapped[int] = mapped_column(ForeignKey("supplier_events.id"))


class ActionToken(Base):
    """Persist the existing ActionToken mapping."""

    __tablename__ = "identity_action_tokens"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    purpose: Mapped[str] = mapped_column(String(32))
    expires_at: Mapped[float]
    used_at: Mapped[float | None]
    version: Mapped[int] = mapped_column(default=1)
    __mapper_args__ = {"version_id_col": version}


class MFAEnrollment(Base):
    """Persist the existing MFAEnrollment mapping."""

    __tablename__ = "mfa_enrollments"
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    ciphertext: Mapped[str] = mapped_column(String(500))
    expires_at: Mapped[float]


class RateBucket(Base):
    """Persist the existing RateBucket mapping."""

    __tablename__ = "auth_rate_buckets"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    count: Mapped[int]
    expires_at: Mapped[float] = mapped_column(index=True)


class MailOutbox(Base):
    """Persist the existing MailOutbox mapping."""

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
    """Persist the existing SecurityEvent mapping."""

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


class PeriodLock(TenantOwned, Base):
    """Persist the immutable closure of one tenant reporting year."""

    __tablename__ = "period_locks"
    __table_args__ = (UniqueConstraint("tenant_id", "year", name="uq_period_locks_tenant_year"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    year: Mapped[int] = mapped_column(index=True)
    actor: Mapped[str] = mapped_column(String(200))
    note: Mapped[str] = mapped_column(String(500), default="")
    methodology_version: Mapped[str] = mapped_column(String(100), default="")
    created_at: Mapped[datetime] = mapped_column(default=_now)


class Restatement(TenantOwned, Base):
    """Persist an immutable replacement of an inventory in a closed year."""

    __tablename__ = "restatements"

    id: Mapped[int] = mapped_column(primary_key=True)
    year: Mapped[int] = mapped_column(index=True)
    original_inventory_id: Mapped[int | None]
    replacement_inventory_id: Mapped[int] = mapped_column(
        ForeignKey("inventories.id", ondelete="CASCADE"), index=True
    )
    reason: Mapped[str] = mapped_column(String(500))
    actor: Mapped[str] = mapped_column(String(200))
    # restatement: a locked year gained a figure; recalculation: a prior year was re-run
    trigger: Mapped[str] = mapped_column(String(32), default="restatement")
    methodology_version: Mapped[str] = mapped_column(String(100), default="")
    created_at: Mapped[datetime] = mapped_column(default=_now)


class Entity(TenantOwned, Base):
    """Persist one reporting entity: a legal entity or a site whose name appears in activities."""

    __tablename__ = "entities"
    __table_args__ = (UniqueConstraint("tenant_id", "code", name="uq_entities_tenant_code"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(64), index=True)
    name: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(32), default="legal_entity")
    parent_code: Mapped[str | None] = mapped_column(String(64))
    active_from_year: Mapped[int | None]
    active_to_year: Mapped[int | None]
    created_by: Mapped[str] = mapped_column(String(200), default="")
    created_at: Mapped[datetime] = mapped_column(default=_now)
