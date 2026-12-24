"""Independent native ownership, callback, unit-of-work and RLS privilege references."""

from collections.abc import Generator
from typing import Any, cast, get_type_hints
from unittest.mock import MagicMock

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from openscope.infrastructure.persistence.sqlalchemy import database, models, rls, sessions
from tests.support.contracts.compatibility import assert_deleted_module, native_export


@pytest.mark.parametrize(
    "name",
    [
        "Base",
        "TenantOwned",
        "Inventory",
        "ResultLine",
        "ClassificationRun",
        "RunLine",
        "AuditEntry",
        "SupplierMemoryRow",
        "Workspace",
        "User",
        "LoginSession",
        "PortfolioRow",
        "PcafValuationLock",
        "SupplierRequest",
        "SupplierEvent",
        "SupplierEvidence",
        "SupplierQuota",
        "SupplierInventoryState",
        "SupplierInventoryLink",
        "ActionToken",
        "MFAEnrollment",
        "RateBucket",
        "MailOutbox",
        "SecurityEvent",
        "SupplierCapability",
    ],
)
def test_legacy_model_exports_are_identity_aliases_to_one_native_registry(name: str) -> None:
    assert_deleted_module("openscope.api.db")
    cls = getattr(models, name)
    assert cls is native_export("openscope.api.db", name)
    assert cls.__module__ == models.__name__
    if hasattr(cls, "__mapper__"):
        assert cls.__mapper__.registry is models.Base.registry
        assert cls.__table__.metadata is models.Base.metadata


def test_legacy_reload_does_not_duplicate_models_sessions_or_event_listeners() -> None:
    assert_deleted_module("openscope.api.db")
    first = database.Database
    for _ in range(3):
        assert_deleted_module("openscope.api.db")
    assert first is database.Database
    assert native_export("openscope.api.db", "TenantSession") is sessions.TenantSession
    db = database.Database("sqlite://", initialize=False)
    try:
        with db.sessions() as session:
            assert list(session.dispatch.do_orm_execute).count(sessions._tenant_filter) == 1
            assert list(session.dispatch.before_flush).count(sessions._tenant_write) == 1
            assert list(session.dispatch.after_begin).count(sessions._postgres_scope) == 1
            assert session.expire_on_commit is False
    finally:
        db.engine.dispose()


@pytest.mark.parametrize("action", ["flush-only", "commit", "exception"])
def test_native_session_generator_never_adds_commit_on_success(action: str) -> None:
    db = database.Database("sqlite://")
    try:
        generator = cast(Generator[Session, None, None], db.session())
        session = next(generator)
        sessions.bind_tenant(session, "tenant")
        session.add(
            models.Inventory(
                name="synthetic", source="upload", gwp_set="AR6", summary={}, errors=[]
            )
        )
        session.flush()
        if action == "commit":
            session.commit()
        if action == "exception":
            with pytest.raises(RuntimeError, match="synthetic"):
                generator.throw(RuntimeError("synthetic"))
        else:
            generator.close()
        with db.sessions() as current:
            sessions.bind_tenant(current, "tenant")
            assert current.scalar(select(func.count()).select_from(models.Inventory)) == int(
                action == "commit"
            )
    finally:
        db.engine.dispose()


@pytest.mark.parametrize("inside", [False, True])
def test_native_tenant_binding_preserves_postgres_transaction_local_scope(inside: bool) -> None:
    session = MagicMock(spec=Session)
    session.info = {}
    session.in_transaction.return_value = inside
    session.get_bind.return_value.dialect.name = "postgresql"
    sessions.bind_tenant(session, "tenant-a")
    assert session.info == {"tenant_id": "tenant-a"}
    if inside:
        statement, params = session.execute.call_args.args
        assert str(statement) == "SELECT set_config('openscope.tenant_id', :tenant, true)"
        assert params == {"tenant": "tenant-a"}
    else:
        session.execute.assert_not_called()


@pytest.mark.parametrize("tenant", [None, "tenant-a"])
def test_native_after_begin_uses_existing_legacy_fallback_and_local_binding(
    tenant: str | None,
) -> None:
    session = Session()
    if tenant is not None:
        session.info["tenant_id"] = tenant
    connection = MagicMock()
    connection.dialect.name = "postgresql"
    sessions._postgres_scope(session, None, connection)
    statement, params = connection.execute.call_args.args
    assert str(statement) == "SELECT set_config('openscope.tenant_id', :tenant, true)"
    assert params == {"tenant": tenant or "legacy"}
    session.close()


@pytest.mark.parametrize("privilege", range(5))
def test_native_rls_runtime_rejects_each_existing_bypass_privilege(privilege: int) -> None:
    engine = MagicMock()
    engine.dialect.name = "postgresql"
    connection = engine.connect.return_value.__enter__.return_value
    values = [False] * 5
    values[privilege] = True
    connection.execute.return_value.one.return_value = tuple(values)
    with pytest.raises(ValueError, match="must not be superuser or BYPASSRLS"):
        rls.verify_runtime(engine)
    assert connection.execute.call_count == 1


def test_native_sqlite_enforces_foreign_keys_and_fresh_session_identity_maps() -> None:
    db = database.Database("sqlite://")
    try:
        with db.engine.connect() as connection:
            assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1
        with db.sessions() as first, db.sessions() as second:
            assert first is not second and first.identity_map is not second.identity_map
            assert isinstance(first, sessions.TenantSession)
    finally:
        db.engine.dispose()


def test_legacy_helper_annotations_still_resolve_actual_canonical_classes() -> None:

    expected: dict[str, dict[str, Any]] = {
        "event": {"row": models.SupplierRequest, "return": models.SupplierEvent},
        "owned": {"return": models.SupplierRequest},
        "attached": {"row": models.SupplierRequest, "return": list[models.SupplierEvidence]},
        "editable": {"row": models.SupplierRequest},
        "download": {"row": models.SupplierEvidence},
        "route_bindings": {"database": database.Database},
    }
    for name, hints in expected.items():
        actual = get_type_hints(native_export("openscope.api.supplier_engagement", name))
        for key, value in hints.items():
            assert actual[key] == value
