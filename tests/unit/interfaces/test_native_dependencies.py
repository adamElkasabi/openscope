"""Explicit native session/upload/capability dependencies without old API composition."""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from contextlib import contextmanager
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import patch

import pytest
from fastapi import HTTPException, Request, UploadFile
from sqlalchemy.orm import Session

from openscope.infrastructure.persistence.sqlalchemy.database import Database
from openscope.interfaces.api.dependencies import session_dependency, supplier_portal, upload_reader


def request() -> Request:
    return Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/",
            "headers": [],
            "state": {"tenant_id": "synthetic"},
            "client": ("synthetic-client", 123),
        }
    )


@pytest.mark.parametrize("abort", [False, True])
def test_session_yields_same_tenant_bound_session_and_closes_without_auto_commit(
    abort: bool,
) -> None:
    trace: list[Any] = []
    session = SimpleNamespace(info={})

    @contextmanager
    def sessions() -> Iterator[Any]:
        trace.append("open")
        try:
            yield session
        finally:
            trace.append(["close", dict(session.info)])

    database = cast(Database, SimpleNamespace(sessions=sessions))
    dependency = session_dependency(database)
    generator = dependency(request())
    assert next(generator) is cast(Session, session)
    assert trace == ["open"] and session.info == {"tenant_id": "synthetic"}
    if abort:
        with pytest.raises(ValueError, match="synthetic abort"):
            cast(Any, generator).throw(ValueError("synthetic abort"))
    else:
        with pytest.raises(StopIteration):
            next(generator)
    assert trace == ["open", ["close", {"tenant_id": "synthetic"}]]


@pytest.mark.parametrize("length", [0, 4, 5])
def test_upload_reads_once_at_bound_plus_one_with_strict_greater_than_rejection(
    length: int,
) -> None:
    trace: list[int] = []

    async def read(size: int) -> bytes:
        trace.append(size)
        return b"x" * length

    file = cast(UploadFile, SimpleNamespace(read=read))

    async def execute() -> bytes:
        return await upload_reader(4)(file)

    if length > 4:
        with pytest.raises(HTTPException) as error:
            asyncio.run(execute())
        assert (error.value.status_code, error.value.detail) == (413, "File too large (max 0 MB)")
    else:
        assert asyncio.run(execute()) == b"x" * length
    assert trace == [5]


@pytest.mark.parametrize(
    "case,status",
    [
        ("missing-header", 401),
        ("wrong-scheme", 401),
        ("empty", 404),
        ("long", 404),
        ("ip-blocked", 429),
        ("token-blocked", 429),
        ("missing-capability", 404),
        ("missing-row", 404),
        ("revoked", 404),
        ("expires-now", 404),
        ("valid", 200),
    ],
)
def test_portal_authentication_throttle_tenant_bind_and_session_scope(
    case: str, status: int
) -> None:
    trace: list[Any] = []
    row = SimpleNamespace(
        status="revoked" if case == "revoked" else "invited",
        expires_at=100 if case == "expires-now" else 101,
    )
    capability = SimpleNamespace(tenant_id="supplier-tenant", request_id=7)

    def get(model: Any, key: Any) -> Any:
        trace.append(["get", model.__name__, key])
        if model.__name__ == "SupplierCapability":
            return None if case == "missing-capability" else capability
        return None if case == "missing-row" else row

    session = SimpleNamespace(get=get)

    @contextmanager
    def sessions() -> Iterator[Any]:
        trace.append("open")
        try:
            yield session
        finally:
            trace.append("close")

    def digest(token: str) -> str:
        trace.append(["digest", token])
        return "synthetic-digest"

    def throttle(key: str, *, limit: int) -> bool:
        trace.append(["throttle", key, limit])
        return not (
            (case == "ip-blocked" and limit == 240) or (case == "token-blocked" and limit == 120)
        )

    def clock() -> float:
        trace.append("clock")
        return 100

    def bind(value: Any, tenant: str) -> None:
        assert value is session
        trace.append(["bind", tenant])

    headers = {
        "missing-header": None,
        "wrong-scheme": "Basic synthetic",
        "empty": "Bearer ",
        "long": "Bearer " + "x" * 129,
    }
    dependency = supplier_portal(
        cast(Database, SimpleNamespace(sessions=sessions)),
        throttle=throttle,
        digest=digest,
        clock=clock,
    )
    generator = dependency(request(), headers.get(case, "Bearer synthetic"))
    with patch("openscope.interfaces.api.dependencies.bind_tenant", side_effect=bind):
        if status != 200:
            with pytest.raises(HTTPException) as error:
                next(generator)
            assert error.value.status_code == status
            if status == 429:
                assert error.value.headers == {"Retry-After": "600"}
        else:
            assert next(generator) == cast(Any, (session, row))
            assert trace[-1] == "clock" and "close" not in trace
            cast(Any, generator).close()
    expected: list[Any] = []
    if case not in headers:
        expected += [["throttle", "supplier-ip:synthetic-client", 240]]
        if case != "ip-blocked":
            expected += [
                ["digest", "synthetic"],
                ["throttle", "supplier-token:synthetic-digest", 120],
            ]
            if case != "token-blocked":
                expected += [
                    "open",
                    ["digest", "synthetic"],
                    ["get", "SupplierCapability", "synthetic-digest"],
                ]
                if case != "missing-capability":
                    expected += [["bind", "supplier-tenant"], ["get", "SupplierRequest", 7]]
                    if case not in {"missing-row", "revoked"}:
                        expected += ["clock"]
                expected += ["close"]
    assert trace == expected


@pytest.mark.parametrize("module", ["openscope.interfaces.api.app", "openscope.api.app"])
def test_lazy_app_attribute_constructs_fresh_instances_only_when_requested(module: str) -> None:
    import importlib

    entry = importlib.import_module(module)
    first, second = object(), object()
    with patch.object(entry, "create_app", side_effect=[first, second]) as factory:
        assert "app" not in vars(entry)
        assert entry.__getattr__("app") is first
        assert entry.__getattr__("app") is second
        assert factory.call_args_list == [(), ()]


@pytest.mark.parametrize(
    "url,auto,expected",
    [
        ("sqlite://", False, True),
        ("postgresql://synthetic", False, False),
        ("postgresql+psycopg://synthetic", False, False),
        ("postgresql://synthetic", True, True),
    ],
)
def test_native_root_preserves_database_initialization_condition(
    url: str, auto: bool, expected: bool
) -> None:
    from openscope import bootstrap
    from openscope.infrastructure.system.settings import Settings

    class StopConstruction(Exception):
        pass

    with (
        patch.object(bootstrap, "Database", side_effect=StopConstruction) as database,
        pytest.raises(StopConstruction),
    ):
        bootstrap.create_app(
            Settings(auth_enabled=False, datasets=[], db_url=url, db_auto_migrate=auto)
        )
    database.assert_called_once_with(url, initialize=expected)


def test_incompatible_modes_fail_before_database_or_service_creation() -> None:
    from openscope import bootstrap
    from openscope.infrastructure.system.settings import Settings

    with (
        patch.object(bootstrap, "Database") as database,
        patch.object(bootstrap, "Service") as service,
        pytest.raises(
            ValueError, match="Authenticated mode and public demo mode are mutually exclusive"
        ),
    ):
        bootstrap.create_app(Settings(auth_enabled=True, public_demo=True))
    database.assert_not_called()
    service.assert_not_called()
