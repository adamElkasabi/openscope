"""Canonical tenant-bound sessions; authenticated binding remains the trust boundary."""

from __future__ import annotations

from typing import Any

from sqlalchemy import event, text
from sqlalchemy.orm import Session, with_loader_criteria

from openscope.infrastructure.persistence.sqlalchemy.models import (
    PcafValuationLock,
    PeriodLock,
    Restatement,
    SupplierEvent,
    SupplierInventoryLink,
    TenantOwned,
)


class TenantSession(Session):
    """Every request uses a fresh, single-tenant identity map."""


@event.listens_for(TenantSession, "do_orm_execute")
def _tenant_filter(state: Any) -> None:  # noqa: ANN401 - Preserve existing SQLAlchemy callback signatures.
    """Retain the original tenant filter operation."""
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
def _tenant_write(session: Session, *_: Any) -> None:  # noqa: ANN401 - Preserve existing SQLAlchemy callback signatures.
    """Retain the original tenant write operation."""
    tenant = session.info.get("tenant_id", "legacy")
    for obj in session.new | session.dirty | session.deleted:
        if isinstance(obj, (SupplierEvent, SupplierInventoryLink)) and obj not in session.new:
            raise ValueError("Supplier history and lineage are immutable")
        if isinstance(obj, PcafValuationLock) and obj not in session.new:
            raise ValueError("Frozen PCAF valuations cannot be mutated or deleted")
        if isinstance(obj, (PeriodLock, Restatement)) and obj not in session.new:
            raise ValueError("Period locks and restatements are immutable")
        if isinstance(obj, TenantOwned):
            if obj in session.new and obj.tenant_id is None:
                obj.tenant_id = tenant
            if obj.tenant_id != tenant:
                raise ValueError("Cross-tenant write blocked")


@event.listens_for(TenantSession, "after_begin")
def _postgres_scope(session: Session, _transaction: Any, connection: Any) -> None:  # noqa: ANN401 - Preserve existing SQLAlchemy callback signatures.
    """Retain the original postgres scope operation."""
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
