"""Native feature ownership, real consumption and no inward legacy/composition feedback."""

from __future__ import annotations

import ast
import importlib
import inspect
import subprocess
import sys
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from fastapi.routing import APIRoute

FEATURES = (
    "metadata",
    "factors",
    "inventories",
    "disclosure",
    "pathways",
    "classification",
    "demo",
    "identity",
    "pcaf",
    "xbrl",
    "suppliers",
)


def check_route(source: str) -> None:
    tree = ast.parse(source)
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom):
            module = n.module or ""
            assert not module.startswith(("openscope.api", "openscope.bootstrap"))
            assert module != "openscope.infrastructure.system.settings"
            assert module != "sqlalchemy" and module != "sqlalchemy.sql"
            assert not any(
                a.name in {"Database", "Service", "SqlAlchemySnapshotStore"} for a in n.names
            )
        if isinstance(n, ast.Import):
            assert not any(
                a.name.startswith(("openscope.api", "openscope.bootstrap")) for a in n.names
            )
        if isinstance(n, ast.Call):
            name = ast.unparse(n.func)
            assert name not in {
                "open",
                "eval",
                "exec",
                "__import__",
                "getattr",
                "importlib.import_module",
                "create_engine",
                "select",
                "Database",
                "Service",
                "SqlAlchemySnapshotStore",
            }
            assert name == "session_use_cases.sessions" or name.split(".")[-1] not in {
                "commit",
                "flush",
                "rollback",
                "execute",
                "scalar",
                "scalars",
                "sessions",
                "read_bytes",
                "read_text",
                "write_bytes",
                "write_text",
                "getenv",
            }
            assert name not in {"session.get", "s.get", "session.add", "session.delete"}


@pytest.mark.parametrize("feature", FEATURES)
def test_native_routes_have_no_legacy_or_concrete_assembly_feedback(feature: str) -> None:
    name = "openscope.interfaces.api.routes." + feature
    module = importlib.import_module(name)
    assert module.__file__ is not None
    check_route(Path(module.__file__).read_text())
    code = f"""
import importlib,sys
from unittest.mock import patch
with patch('sqlalchemy.create_engine',side_effect=AssertionError('import-time engine')):
    importlib.import_module({name!r})
assert not any(n=='openscope.api' or n.startswith('openscope.api.') for n in sys.modules)
assert 'openscope.bootstrap' not in sys.modules
"""
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    "source",
    [
        "from openscope.api.service import Service",
        "from openscope.bootstrap import create_app",
        "from openscope.infrastructure.system.settings import Settings",
        "import openscope.api.auth",
        "from sqlalchemy import select",
        "from sqlalchemy.sql import select",
        "session.commit()",
        "session.execute('x')",
        "session.get(User, 'x')",
        "database.sessions()",
        "path.read_bytes()",
        "open('x')",
        "eval('x')",
        "__import__('os')",
        "getattr(module, 'commit')()",
        "SqlAlchemySnapshotStore(session)",
    ],
)
def test_thin_route_guard_rejects_outward_feedback_and_hidden_io(source: str) -> None:
    with pytest.raises(AssertionError):
        check_route(source)


def flattened(routes: Any) -> list[APIRoute]:
    values: list[APIRoute] = []
    for route in routes:
        if isinstance(route, APIRoute):
            values.append(route)
        elif hasattr(route, "original_router"):
            values.extend(flattened(route.original_router.routes))
    return values


def test_actual_root_consumes_all_native_handlers_not_compatibility_factories() -> None:
    from openscope import bootstrap
    from openscope.api import app as old_app
    from openscope.infrastructure.system.settings import Settings
    from openscope.interfaces.api import app as native_app

    assert old_app.create_app is native_app.create_app is bootstrap.create_app
    with (
        patch("openscope.api.auth.router", side_effect=AssertionError("old auth factory")),
        patch(
            "openscope.api.extensions.router", side_effect=AssertionError("old aggregate factory")
        ),
        patch(
            "openscope.api.supplier_engagement.router",
            side_effect=AssertionError("old supplier factory"),
        ),
    ):
        app = native_app.create_app(Settings(auth_enabled=False, datasets=[]))
    try:
        routes = flattened(app.routes)
        assert len(routes) == 68
        assert {route.endpoint.__module__.rsplit(".", 1)[-1] for route in routes} == set(FEATURES)
        assert all(
            route.endpoint.__module__.startswith("openscope.interfaces.api.routes.")
            for route in routes
        )
        dependencies = [
            d.call
            for route in routes
            for d in route.dependant.dependencies
            if getattr(d.call, "__name__", "") == "get_session"
        ]
        assert dependencies and len({id(d) for d in dependencies}) == 1
        assert dependencies[0].__module__ == "openscope.interfaces.api.dependencies"
        portal = [
            d.call
            for route in routes
            for d in route.dependant.dependencies
            if getattr(d.call, "__name__", "") == "portal_session"
        ]
        assert portal and len({id(d) for d in portal}) == 1
        assert portal[0].__module__ == "openscope.interfaces.api.dependencies"
    finally:
        app.state.database.engine.dispose()


def test_root_has_assembly_but_no_handlers_sql_or_transaction_algorithms() -> None:
    from openscope import bootstrap

    tree = ast.parse(inspect.getsource(bootstrap))
    assert (
        len([n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))])
        == 1
    )
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            assert ast.unparse(n.func) == "inventory_cases.delete" or ast.unparse(n.func).split(
                "."
            )[-1] not in {
                "get",
                "post",
                "delete",
                "put",
                "patch",
                "commit",
                "flush",
                "execute",
                "scalar",
                "scalars",
                "select",
            }
    for module in ["openscope.interfaces.api.app", "openscope.api.app"]:
        code = f"""
import importlib
from unittest.mock import patch
with patch('sqlalchemy.create_engine',side_effect=AssertionError('import-time engine')):
    module=importlib.import_module({module!r})
assert 'app' not in vars(module)
try: module.__getattr__('unknown')
except AttributeError as error: assert error.args==('unknown',)
else: raise AssertionError('unknown lazy attribute')
"""
        result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
