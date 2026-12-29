"""Pre-11a schema, additive initialization, tenant/session and RLS statement references.

The captured expectations are additive-safe only in one direction: the assurance pack
appended `period_locks` and `restatements` to the mapped schema, to `TENANT_TABLES` and to
the RLS statements. Those entries were added to the fixture deliberately; no pre-existing
entry was re-captured from migrated code.
"""

from __future__ import annotations

import copy
import importlib
import json
import sqlite3
from collections.abc import Generator
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, cast
from unittest.mock import MagicMock, Mock, patch

from sqlalchemy import Table, delete, event, inspect, select, update
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, configure_mappers
from sqlalchemy.schema import CreateIndex, CreateTable

from openscope.infrastructure.persistence.sqlalchemy import database as db__database
from openscope.infrastructure.persistence.sqlalchemy import models as db__models
from openscope.infrastructure.persistence.sqlalchemy import rls as rls__rls
from openscope.infrastructure.persistence.sqlalchemy import sessions as db__sessions
from tests.support.contracts.compatibility import native_export


def normalize(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): normalize(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [normalize(v) for v in value]
    if hasattr(value, "isoformat"):
        return "<generated-date>"
    if (
        isinstance(value, str)
        and len(value) > 19
        and value[4:5] == "-"
        and value[10:11] in {"T", " "}
    ):
        return "<generated-date>"
    return value


def schema_probe() -> dict[str, Any]:
    configure_mappers()
    dialects = {
        "sqlite": cast(Any, sqlite.dialect)(),
        "postgresql": cast(Any, postgresql.dialect)(),
    }
    tables = {}
    for name, table in db__models.Base.metadata.tables.items():
        tables[name] = {
            "columns": [
                {
                    "name": c.name,
                    "type": {key: c.type.compile(dialect=d) for key, d in dialects.items()},
                    "nullable": c.nullable,
                    "primary_key": c.primary_key,
                    "unique": c.unique,
                    "index": c.index,
                    "default": (
                        getattr(cast(Any, c.default).arg, "__name__", cast(Any, c.default).arg)
                        if c.default is not None
                        else None
                    ),
                    "server_default": str(cast(Any, c.server_default).arg)
                    if c.server_default is not None
                    else None,
                    "foreign_keys": sorted(
                        (f.target_fullname, f.ondelete, f.onupdate) for f in c.foreign_keys
                    ),
                }
                for c in table.columns
            ],
            "ddl": {key: str(CreateTable(table).compile(dialect=d)) for key, d in dialects.items()},
            "indexes": sorted(
                [
                    {
                        "name": i.name,
                        "unique": i.unique,
                        "columns": [c.name for c in i.columns],
                        "ddl": {
                            key: str(CreateIndex(i).compile(dialect=d))
                            for key, d in dialects.items()
                        },
                    }
                    for i in table.indexes
                ],
                key=lambda x: str(cast(dict[str, Any], x)["name"]),
            ),
        }
    mappers = {}
    for mapper in sorted(db__models.Base.registry.mappers, key=lambda m: m.class_.__name__):
        mappers[mapper.class_.__name__] = {
            "table": cast(Table, mapper.local_table).name,
            "version": mapper.version_id_col.name if mapper.version_id_col is not None else None,
            "properties": list(mapper.attrs.keys()),
            "relationships": [
                {
                    "key": rel.key,
                    "target": rel.mapper.class_.__name__,
                    "back_populates": rel.back_populates,
                    "cascade": sorted(rel.cascade),
                    "order_by": [str(c) for c in rel.order_by]
                    if rel.order_by is not False
                    else False,
                }
                for rel in mapper.relationships
            ],
        }
    return cast(
        dict[str, Any],
        normalize(
            {
                "table_order": list(db__models.Base.metadata.tables),
                "tables": tables,
                "mappers": mappers,
                "tenant_tables": list(rls__rls.TENANT_TABLES),
            }
        ),
    )


def normalize_index_runs(statements: list[Any]) -> list[Any]:
    """Only unordered SQLAlchemy index-set enumeration is canonicalized, within contiguous runs."""
    result: list[Any] = []
    pending: list[Any] = []
    for statement in statements:
        if statement["sql"].lstrip().startswith(("CREATE INDEX ", "CREATE UNIQUE INDEX ")):
            pending.append(statement)
        else:
            result.extend(sorted(pending, key=lambda x: str(x["sql"])))
            pending.clear()
            result.append(statement)
    result.extend(sorted(pending, key=lambda x: str(x["sql"])))
    return result


def initialize_probe(mode: str) -> dict[str, Any]:
    with TemporaryDirectory(prefix="persistence-contract-", dir="/var/tmp") as folder:
        path = Path(folder) / "reference.db"
        if mode == "legacy-core":
            with closing(sqlite3.connect(path)) as c, c:
                c.execute("CREATE TABLE inventories (id INTEGER PRIMARY KEY, name TEXT)")
                c.execute("INSERT INTO inventories VALUES (1,'historical inventory')")
                c.execute("CREATE TABLE supplier_memory (key TEXT PRIMARY KEY,data JSON)")
                c.execute("INSERT INTO supplier_memory VALUES ('historic','{\"old\":true}')")
        if mode == "legacy-identity-supplier":
            with closing(sqlite3.connect(path)) as c, c:
                c.execute(
                    "CREATE TABLE users (id VARCHAR(64) PRIMARY KEY,email VARCHAR(254)"
                    ",password_hash VARCHAR(300),tenant_id VARCHAR(64),role VARCHAR(20"
                    "))"
                )
                c.execute(
                    "INSERT INTO users VALUES ('u','synthetic@example.test','opaque','"
                    "legacy','admin')"
                )
                c.execute(
                    "CREATE TABLE login_sessions (token_hash VARCHAR(64) PRIMARY KEY,u"
                    "ser_id VARCHAR(64),expires_at FLOAT)"
                )
                c.execute(
                    "CREATE TABLE mail_outbox (id INTEGER PRIMARY KEY,recipient VARCHA"
                    "R(254),subject VARCHAR(200),ciphertext TEXT,expires_at FLOAT,clai"
                    "med_until FLOAT,attempts INTEGER,delivered_at FLOAT)"
                )
                c.execute(
                    "CREATE TABLE supplier_requests (id INTEGER PRIMARY KEY,tenant_id "
                    "VARCHAR(64),supplier VARCHAR(200),email VARCHAR(254),reporting_ye"
                    "ar INTEGER,token_hash VARCHAR(64),expires_at FLOAT,status VARCHAR"
                    "(20),submission JSON,review JSON)"
                )
                c.execute(
                    "INSERT INTO supplier_requests VALUES (1,'legacy','Historical supp"
                    "lier','synthetic@example.test',2025,'historical-hash',1900000000,"
                    "'accepted',?,?)",
                    (
                        json.dumps({"scope1_tco2e": 100, "submitted_at": "2025-12-31T12:00:00Z"}),
                        json.dumps({"note": "Historical review"}),
                    ),
                )
        statements: list[Any] = []

        def sql(
            conn: Any, cursor: Any, statement: str, params: Any, context: Any, many: bool
        ) -> None:
            statements.append({"sql": statement, "params": normalize(params), "executemany": many})

        event.listen(Engine, "before_cursor_execute", sql)
        databases = []
        try:
            for _ in range(2):
                databases.append(
                    db__database.Database(f"sqlite:///{path}", initialize=mode != "uninitialized")
                )
            first = databases[0]
            with first.engine.connect() as conn:
                snapshot = list(
                    conn.exec_driver_sql(
                        "SELECT type,name,tbl_name,sql FROM sqlite_master WHERE name NOT L"
                        "IKE 'sqlite_%' ORDER BY type,name"
                    ).mappings()
                )
                rows = {}
                for name in inspect(conn).get_table_names():
                    rows[name] = [
                        dict(row)
                        for row in conn.exec_driver_sql(f'SELECT * FROM "{name}"').mappings()
                    ]
            return {
                "sql": normalize_index_runs(copy.deepcopy(statements)),
                "schema": normalize([dict(row) for row in snapshot]),
                "rows": normalize(rows),
            }
        finally:
            event.remove(Engine, "before_cursor_execute", sql)
            for database in databases:
                database.engine.dispose()


def runtime_probe(mode: str) -> dict[str, Any]:
    database = db__database.Database("sqlite://")
    result: dict[str, Any] = {}
    try:
        with database.sessions() as session:
            db__sessions.bind_tenant(session, "a")
            request = db__models.SupplierRequest(
                supplier="Synthetic",
                email="s@example.test",
                reporting_year=2025,
                token_hash="opaque",
                expires_at=1900000000,
            )
            session.add(request)
            session.add(
                db__models.Inventory(
                    name="A", source="upload", gwp_set="AR6", summary={}, errors=[]
                )
            )
            session.commit()
            rid = request.id
        with database.sessions() as session:
            db__sessions.bind_tenant(session, "b")
            session.add(
                db__models.Inventory(
                    name="B", source="upload", gwp_set="AR6", summary={}, errors=[]
                )
            )
            session.commit()
        try:
            with database.sessions() as session:
                db__sessions.bind_tenant(session, "a")
                if mode == "visibility":
                    result["a"] = [r.name for r in session.scalars(select(db__models.Inventory))]
                    visible = session.get(db__models.SupplierRequest, rid)
                    assert visible is not None
                    result["request"] = visible.supplier
                elif mode == "cross-write":
                    session.add(
                        db__models.Inventory(
                            tenant_id="b",
                            name="forged",
                            source="upload",
                            gwp_set="AR6",
                            summary={},
                            errors=[],
                        )
                    )
                    session.commit()
                elif mode == "bulk-update":
                    session.execute(update(db__models.Inventory).values(name="forged"))
                elif mode == "bulk-delete":
                    session.execute(delete(db__models.Inventory))
                elif mode in {
                    "history-update",
                    "history-delete",
                    "valuation-update",
                    "valuation-delete",
                }:
                    obj = (
                        db__models.PcafValuationLock(key="key", valuation={})
                        if mode.startswith("valuation")
                        else db__models.SupplierEvent(
                            request_id=rid, kind="submission", actor="synthetic", data={}
                        )
                    )
                    session.add(obj)
                    session.commit()
                    if mode.endswith("delete"):
                        session.delete(obj)
                    elif mode.startswith("valuation"):
                        assert isinstance(obj, db__models.PcafValuationLock)
                        obj.valuation = {"forged": True}
                    else:
                        assert isinstance(obj, db__models.SupplierEvent)
                        obj.data = {"forged": True}
                    session.commit()
                elif mode == "rollback":
                    session.add(
                        db__models.Inventory(
                            name="rolled back",
                            source="upload",
                            gwp_set="AR6",
                            summary={},
                            errors=[],
                        )
                    )
                    session.flush()
                    raise RuntimeError("synthetic failure")
                elif mode == "stale-version":
                    current = session.get(db__models.SupplierRequest, rid)
                    assert current is not None
                    with database.sessions() as other:
                        db__sessions.bind_tenant(other, "a")
                        row = other.get(db__models.SupplierRequest, rid)
                        assert row is not None
                        row.status = "changes_requested"
                        other.commit()
                    current.status = "revoked"
                    session.commit()
        except Exception as error:
            # SQL text/module paths can vary; retain stable exception class and diagnostics.
            result["error"] = {"type": type(error).__name__, "detail": str(error)}
        if mode == "session-generator":
            gen = cast(Generator[Session, None, None], database.session())
            generated_session = next(gen)
            db__sessions.bind_tenant(generated_session, "a")
            generated_session.add(
                db__models.Inventory(
                    name="uncommitted", source="upload", gwp_set="AR6", summary={}, errors=[]
                )
            )
            generated_session.flush()
            gen.close()
        with database.sessions() as session:
            db__sessions.bind_tenant(session, "b")
            result["b"] = [r.name for r in session.scalars(select(db__models.Inventory))]
            result["foreign_request"] = session.get(db__models.SupplierRequest, rid) is None
        with database.sessions() as session:
            db__sessions.bind_tenant(session, "a")
            result["after"] = [r.name for r in session.scalars(select(db__models.Inventory))]
            final_request = session.get(db__models.SupplierRequest, rid)
            assert final_request is not None
            result["status"] = final_request.status
        with database.engine.connect() as conn:
            result["foreign_keys"] = conn.exec_driver_sql("PRAGMA foreign_keys").scalar()
        return result
    finally:
        database.engine.dispose()


def rls_probe(mode: str) -> dict[str, Any]:
    statements: list[Any] = []
    engine = MagicMock()
    engine.dialect.name = "sqlite" if mode == "sqlite-install" else "postgresql"
    conn = Mock()
    engine.begin.return_value.__enter__ = Mock(return_value=conn)
    engine.begin.return_value.__exit__ = Mock(return_value=False)
    engine.connect.return_value.__enter__ = Mock(return_value=conn)
    engine.connect.return_value.__exit__ = Mock(return_value=False)

    def execute(statement: Any, params: Any = None) -> Any:
        statements.append({"sql": str(statement), "params": params})
        response = Mock()
        response.one.return_value = (mode == "bypass-role", False, False, False, False)
        response.one_or_none.return_value = (
            None
            if mode == "missing-table"
            else type(
                "Policy",
                (),
                {
                    "relrowsecurity": mode != "disabled",
                    "relforcerowsecurity": mode != "unforced",
                    "has_policy": mode != "missing-policy",
                    "owns_table": mode == "owner",
                },
            )()
        )
        return response

    conn.execute.side_effect = execute
    reflection = Mock()
    reflection.get_unique_constraints.return_value = (
        [
            {"name": f"{parent}_tenant_identity"}
            for parent in [
                "inventories",
                "classification_runs",
                "supplier_requests",
                "supplier_events",
            ]
        ]
        if mode == "installed"
        else []
    )
    reflection.get_foreign_keys.side_effect = lambda child: (
        [
            {"name": name}
            for name in [
                f"{child}_tenant_parent",
                *[
                    f"{child}_{column}_tenant"
                    for column in [
                        "request_id",
                        "root_id",
                        "head_id",
                        "inventory_id",
                        "parent_id",
                        "event_id",
                    ]
                ],
            ]
        ]
        if mode == "installed"
        else []
    )
    try:
        with patch.object(
            importlib.import_module(rls__rls.install.__module__), "inspect", return_value=reflection
        ):
            if mode in {"install", "installed", "sqlite-install"}:
                rls__rls.install(engine)
            else:
                rls__rls.verify_runtime(engine)
        return {"statements": statements, "error": None}
    except Exception as error:
        return {
            "statements": statements,
            "error": {"type": type(error).__name__, "detail": str(error)},
        }


INITIALIZATION = ["fresh", "uninitialized", "legacy-core", "legacy-identity-supplier"]
RUNTIME = [
    "visibility",
    "cross-write",
    "bulk-update",
    "bulk-delete",
    "history-update",
    "history-delete",
    "valuation-update",
    "valuation-delete",
    "rollback",
    "stale-version",
    "session-generator",
]
RLS = [
    "install",
    "installed",
    "sqlite-install",
    "runtime",
    "bypass-role",
    "missing-table",
    "disabled",
    "unforced",
    "missing-policy",
    "owner",
]


def persistence_compat_signature(function: Any) -> str:
    """Compare original signatures allowing only explicit ORM and Settings ownership moves.

    Aliases retain actual class identity. Their repr necessarily names the canonical
    owner now; do not fake __module__ or mutate function annotations to hide that move.
    Every other character of the historical signature remains checked unchanged.
    """
    import inspect as python_inspect
    import re

    from openscope.infrastructure.persistence.sqlalchemy import database, models, sessions

    owners = [(models, name) for name in _MAPPED_NAMES] + [
        (database, "Database"),
        (sessions, "TenantSession"),
    ]
    value = str(python_inspect.signature(function))
    for owner, name in owners:
        obj = getattr(owner, name)
        assert obj is native_export("openscope.api.db", name)
        value = re.sub(
            r"(?<![\w.])" + re.escape(obj.__module__ + "." + obj.__qualname__) + r"(?![\w.])",
            "openscope.api.db." + name,
            value,
        )
    # Step12b: Settings is the same class at its canonical owner, not a new contract.
    from openscope.infrastructure.system.settings import Settings
    from openscope.infrastructure.system.settings import Settings as HistoricalSettings

    assert HistoricalSettings is Settings
    value = re.sub(
        r"(?<![\w.])" + re.escape(Settings.__module__ + "." + Settings.__qualname__) + r"(?![\w.])",
        "openscope.infrastructure.system.settings.Settings",
        value,
    )
    return value


_MAPPED_NAMES = [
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
]
