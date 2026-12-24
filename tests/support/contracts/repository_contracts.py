"""Pre-11b synthetic SQL/constructor and worker references; no network or customer data."""

from __future__ import annotations

from typing import Any, cast
from unittest.mock import MagicMock

from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import Session

from openscope.infrastructure.persistence.sqlalchemy import (
    identity_stores as identity_store__identity_stores,
)
from openscope.infrastructure.persistence.sqlalchemy import (
    supplier_workflows as supplier_store__supplier_workflows,
)
from tests.support.contracts.identity_adapters import cases as adapter_cases
from tests.support.contracts.identity_adapters import mail_probe
from tests.support.contracts.identity_contracts import settings
from tests.support.contracts.supplier_evidence_contracts import WORKFLOWS, workflow_probe


def query_probe(owner: str, method: str, args: list[Any], kwargs: dict[str, Any]) -> dict[str, Any]:
    trace: list[Any] = []
    session = MagicMock(spec=Session)
    session.info = {"tenant_id": "synthetic"}

    def run(kind: str, statement: Any) -> Any:
        compiled = {}
        for key, dialect in [
            ("sqlite", cast(Any, sqlite.dialect)()),
            ("postgresql", cast(Any, postgresql.dialect)()),
        ]:
            value = statement.compile(dialect=dialect)
            compiled[key] = {"sql": str(value), "params": value.params}
        trace.append({"kind": kind, "query": compiled})
        return [] if kind == "scalars" else None

    session.scalar.side_effect = lambda statement: run("scalar", statement)
    session.scalars.side_effect = lambda statement: run("scalars", statement)

    def get(model: Any, key: Any) -> None:
        trace.append({"kind": "get", "model": model.__name__, "key": key})

    session.get.side_effect = get

    def add(obj: Any) -> None:
        trace.append(
            {
                "kind": "add",
                "model": type(obj).__name__,
                "data": {k: v for k, v in vars(obj).items() if k != "_sa_instance_state"},
            }
        )

    session.add.side_effect = add
    session.flush.side_effect = lambda: trace.append({"kind": "flush"})
    session.commit.side_effect = lambda: trace.append({"kind": "commit"})
    session.rollback.side_effect = lambda: trace.append({"kind": "rollback"})
    session.delete.side_effect = lambda obj: trace.append(
        {"kind": "delete", "id": getattr(obj, "id", None)}
    )
    store = (
        identity_store__identity_stores.IdentityStore(session, settings())
        if owner == "identity"
        else supplier_store__supplier_workflows.SupplierEvidenceStore(
            session, MagicMock(), MagicMock()
        )
    )
    value = getattr(store, method)(*args, **kwargs)
    if hasattr(value, "__table__"):
        value = {"model": type(value).__name__}
    return {"trace": trace, "result": value}


def repository_cases() -> list[dict[str, Any]]:
    identity = [
        ("user", ["u"], {}),
        ("user_by_email", ["synthetic@example.test"], {}),
        ("user_by_email", ["synthetic@example.test"], {"lock": True}),
        ("member", ["u", "t"], {}),
        ("members", ["t"], {}),
        ("add_workspace", ["t", "Workspace"], {}),
        (
            "add_user",
            [],
            dict(
                id="u",
                email="s@example.test",
                password_hash="opaque",
                tenant_id="t",
                role="admin",
                email_verified=False,
                is_active=True,
            ),
        ),
        ("login", ["opaque"], {}),
        ("add_login", ["opaque", "u", 1800000100, True], {}),
        ("logins", ["u", 1800000000], {}),
        ("enrollment", ["u"], {}),
        ("add_enrollment", ["u", "opaque", 1800000100], {}),
        ("events", [], {}),
        ("flush", [], {}),
        ("commit", [], {}),
        ("rollback", [], {}),
    ]
    suppliers = [
        ("requests", [], {}),
        ("history", [7], {}),
        ("evidence", [7], {}),
        ("list_evidence", [7], {}),
        ("active_evidence", [7], {}),
        ("submission_events", [7], {}),
        ("quota", ["t"], {}),
        ("mail", [1], {}),
        ("capability", ["opaque"], {}),
        ("tenant_id", [], {}),
        (
            "add_request",
            [],
            dict(
                supplier="Synthetic",
                email="s@example.test",
                reporting_year=2025,
                token_hash="opaque",
                expires_at=1800000100,
                status="invited",
            ),
        ),
        ("add_capability", [], dict(token_hash="opaque", tenant_id="t", request_id=7)),
        (
            "add_mail",
            [],
            dict(
                recipient="s@example.test",
                subject="Synthetic",
                supplier_tenant_id="t",
                supplier_request_id=7,
                ciphertext="opaque",
                expires_at=1800000100,
                claimed_until=0,
                attempts=0,
                delivered_at=None,
            ),
        ),
        ("add_state", [], dict(root_id=1, head_id=2, allocations={})),
        ("add_link", [], dict(inventory_id=2, root_id=1, parent_id=1, event_id=3)),
        ("add_quota", [], dict(tenant_id="t", size_bytes=0)),
        ("flush", [], {}),
        ("commit", [], {}),
    ]
    return [
        {
            "name": f"{owner}-{i}-{method}",
            "owner": owner,
            "method": method,
            "args": args,
            "kwargs": kwargs,
        }
        for owner, items in [("identity", identity), ("supplier", suppliers)]
        for i, (method, args, kwargs) in enumerate(items)
    ]


def worker_cases() -> dict[str, Any]:
    """Reuse independent existing probes while genuinely recapturing accepted 11a behavior."""
    return {
        "mail": [{**case, "expected": mail_probe(case)} for case in adapter_cases()["mail"]],
        "evidence": [{"name": mode, "expected": workflow_probe(mode)} for mode in WORKFLOWS],
    }
