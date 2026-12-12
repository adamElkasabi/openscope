"""Persistence: SQLAlchemy models.

Calculation results and classified lines are stored as JSON documents next to a few
indexed columns used for filtering. The library's Pydantic models remain the source of
truth for their shape, so the database never drifts from the engine.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, ForeignKey, String, create_engine, event, inspect, text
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


class LoginSession(Base):
    __tablename__ = "login_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    expires_at: Mapped[float]


class PortfolioRow(TenantOwned, Base):
    __tablename__ = "pcaf_portfolios"
    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(default=_now)
    data: Mapped[dict[str, Any]]
    result: Mapped[dict[str, Any]]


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
        if isinstance(obj, TenantOwned):
            if obj in session.new and obj.tenant_id is None:
                obj.tenant_id = tenant
            if obj.tenant_id != tenant:
                raise ValueError("Cross-tenant write blocked")


class Database:
    def __init__(self, url: str) -> None:
        connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
        self.engine: Engine = create_engine(url, connect_args=connect_args)
        if url.startswith("sqlite"):
            event.listen(self.engine, "connect", _sqlite_fk_on)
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
        Base.metadata.create_all(self.engine)
        self.sessions = sessionmaker(self.engine, class_=TenantSession, expire_on_commit=False)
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

    def session(self) -> Iterator[Session]:
        with self.sessions() as s:
            yield s


def _sqlite_fk_on(dbapi_conn: Any, _record: Any) -> None:
    cur = dbapi_conn.cursor()
    cur.execute("PRAGMA foreign_keys=ON")
    cur.close()
