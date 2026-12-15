"""Configuration and middleware own consumed implementations without reverse dependencies."""

import ast
import importlib
import inspect
import subprocess
import sys
from pathlib import Path

import pytest

_MODULES = [
    "openscope.infrastructure.system.settings",
    "openscope.interfaces.api.middleware.protection",
    "openscope.interfaces.api.middleware.authentication",
    "openscope.interfaces.api.middleware.evidence",
    "openscope.infrastructure.persistence.sqlalchemy.authentication",
]


def check_source(source: str, kind: str) -> None:
    """Reject adapter feedback and hidden I/O in the extracted request middleware."""
    allowed = {
        "settings": {"__future__", "os", "dataclasses", "pathlib"},
        "middleware": {
            "__future__",
            "math",
            "time",
            "collections",
            "collections.abc",
            "dataclasses",
            "typing",
            "starlette.middleware.base",
            "starlette.requests",
            "starlette.responses",
            "starlette.types",
        },
        "persistence": {
            "__future__",
            "collections.abc",
            "typing",
            "sqlalchemy.orm",
            "openscope.infrastructure.persistence.sqlalchemy",
            "openscope.infrastructure.persistence.sqlalchemy.database",
        },
    }[kind]
    for n in ast.walk(ast.parse(source)):
        if isinstance(n, ast.ImportFrom):
            assert not n.level and n.module in allowed
        elif isinstance(n, ast.Import):
            assert all(a.name in allowed for a in n.names)
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
            assert n.func.id not in {"open", "eval", "exec", "__import__"}
        if kind == "middleware" and isinstance(n, ast.Attribute):
            assert n.attr not in {
                "getenv",
                "environ",
                "sessions",
                "scalar",
                "scalars",
                "commit",
                "execute",
                "rollback",
            }


@pytest.mark.parametrize("name", _MODULES)
def test_native_sources_and_cold_imports_have_no_legacy_api_feedback(name: str) -> None:
    module = importlib.import_module(name)
    assert module.__file__ is not None
    kind = (
        "settings"
        if name.endswith("settings")
        else "persistence"
        if ".persistence." in name
        else "middleware"
    )
    check_source(Path(module.__file__).read_text(), kind)
    forbidden = ["fastapi", "smtplib", "cryptography", "pyotp", "anthropic"]
    if kind == "settings":
        forbidden += ["sqlalchemy", "starlette"]
    elif kind == "middleware":
        forbidden += ["sqlalchemy", "openscope.infrastructure.system.settings"]
    code = f"""
import importlib,sys
importlib.import_module({name!r})
assert not any(n=='openscope.api' or n.startswith('openscope.api.') for n in sys.modules)
assert not any(n in sys.modules for n in {forbidden!r})
"""
    if kind == "persistence":
        code = code.replace(
            "importlib.import_module(",
            "from unittest.mock import patch\n"
            "with patch('sqlalchemy.create_engine',"
            "side_effect=AssertionError('import-time engine')):importlib.import_module(",
        )
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    "kind,source",
    [
        ("settings", "from openscope.api import app"),
        ("settings", "import sqlalchemy"),
        ("settings", "import starlette"),
        ("middleware", "from openscope.api.settings import Settings"),
        ("middleware", "from openscope.infrastructure.persistence.sqlalchemy import models"),
        ("middleware", "import os"),
        ("middleware", "session.commit()"),
        ("middleware", "database.sessions()"),
        ("middleware", "open('file')"),
        ("middleware", "eval('1')"),
        ("middleware", "__import__('os')"),
        ("persistence", "from starlette.requests import Request"),
        (
            "persistence",
            "from openscope.interfaces.api.middleware.authentication import IdentityState",
        ),
        ("persistence", "from openscope.api import db"),
        ("persistence", "from openscope.infrastructure.system.settings import Settings"),
    ],
)
def test_native_boundary_guards_reject_feedback_and_ambient_io(kind: str, source: str) -> None:
    with pytest.raises(AssertionError):
        check_source(source, kind)


@pytest.mark.parametrize("module", ["settings", "protection"])
def test_old_settings_and_protection_are_import_aliases_only(module: str) -> None:
    value = importlib.import_module("openscope.api." + module)
    assert value.__file__ is not None
    tree = ast.parse(Path(value.__file__).read_text())
    assert not any(
        isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Call))
        for n in ast.walk(tree)
    )
    for n in tree.body:
        if isinstance(n, ast.ImportFrom):
            assert all(a.name == a.asname for a in n.names)


def test_compatibility_constructors_inherit_native_dispatch_and_body_implementation() -> None:
    from openscope.api import auth, supplier_evidence
    from openscope.interfaces.api.middleware import authentication, evidence

    assert auth.AuthMiddleware.dispatch is authentication.AuthMiddleware.dispatch
    assert supplier_evidence.EvidenceBodyLimit.__call__ is evidence.EvidenceBodyLimit.__call__
    for cls in (auth.AuthMiddleware, supplier_evidence.EvidenceBodyLimit):
        tree = ast.parse(inspect.getsource(cls))
        assert {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)} == {"__init__"}


def test_actual_app_consumes_native_middleware_and_canonical_settings() -> None:
    from openscope.api import app, service, settings
    from openscope.infrastructure.system.settings import Settings
    from openscope.interfaces.api.middleware.authentication import AuthMiddleware

    assert settings.Settings is vars(service)["Settings"] is vars(app)["Settings"] is Settings
    assert vars(app)["AuthMiddleware"] is AuthMiddleware
    assert app.__file__ is not None
    text = Path(app.__file__).read_text()
    assert "from openscope.interfaces.api.middleware.evidence import EvidenceBodyLimit" in text
    assert "from openscope.api.supplier_evidence import EvidenceBodyLimit" not in text


def test_all_production_consumers_import_settings_from_canonical_owner() -> None:
    import openscope

    assert openscope.__file__ is not None
    for p in Path(openscope.__file__).parent.rglob("*.py"):
        for n in ast.walk(ast.parse(p.read_text())):
            if isinstance(n, ast.ImportFrom):
                assert n.module != "openscope.api.settings", str(p)
                assert n.module != "openscope.api.protection", str(p)
