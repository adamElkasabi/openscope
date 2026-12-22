"""Supplier application must not import transport, persistence or concrete adapters."""

import ast
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

_ALLOWED = {
    "__future__",
    "copy",
    "collections.abc",
    "dataclasses",
    "enum",
    "datetime",
    "typing",
    "openscope.suppliers.application",
    "openscope.suppliers.application.commands",
    "openscope.suppliers.application.evidence_ports",
    "openscope.suppliers.application.models",
    "openscope.suppliers.application.ports",
}


def check_application(source: str) -> None:
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom):
            assert not node.level and node.module in _ALLOWED
        elif isinstance(node, ast.Import):
            assert all(alias.name in _ALLOWED for alias in node.names)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id not in {"open", "__import__", "eval", "exec"}
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            assert node.func.attr not in {"today", "utcnow", "model_dump", "model_validate"}
            if node.func.attr == "now":
                assert ast.unparse(node.func.value) == "deps.timestamps"


def test_application_imports_are_inward_and_ports_are_consumed() -> None:
    spec = importlib.util.find_spec("openscope.suppliers.application")
    assert spec is not None and spec.submodule_search_locations is not None
    root = Path(next(iter(spec.submodule_search_locations)))
    calls: set[str] = set()
    for path in root.rglob("*.py"):
        check_application(path.read_text())
        calls |= {
            ast.unparse(n.func)
            for n in ast.walk(ast.parse(path.read_text()))
            if isinstance(n, ast.Call)
        }
    tree = ast.parse((root / "ports.py").read_text())
    store = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Store")
    for method in store.body:
        if isinstance(method, ast.FunctionDef):
            assert "deps.store." + method.name in calls


@pytest.mark.parametrize(
    "source",
    [
        "from openscope.api import db",
        "from openscope.api.supplier_engagement import SupplierSubmission",
        "from openscope.interfaces.api.workspace.composition import Workspace, create_workspace",
        "from fastapi import HTTPException",
        "import sqlalchemy",
        "from openscope.api.settings import Settings",
        "import smtplib",
        "import secrets",
        "import time",
        "from pathlib import Path",
        "from .ports import Store",
        "open('evidence')",
        "__import__('socket')",
        "datetime.now()",
        "date.today()",
        "body.model_dump()",
        "Allocation.model_validate({})",
    ],
)
def test_application_guard_rejects_adapter_and_ambient_dependencies(source: str) -> None:
    with pytest.raises(AssertionError):
        check_application(source)


@pytest.mark.parametrize(
    "module",
    [
        "__init__",
        "commands",
        "models",
        "ports",
        "requests",
        "submissions",
        "incorporation",
        "evidence",
        "evidence_ports",
    ],
)
def test_cold_application_import_loads_no_adapter(module: str) -> None:
    name = "openscope.suppliers.application" + ("." + module if module != "__init__" else "")
    code = f"""
import importlib,sys
importlib.import_module({name!r})
assert not any(n == 'openscope.api' or n.startswith('openscope.api.') for n in sys.modules)
assert not any(n in sys.modules for n in ['fastapi','sqlalchemy','smtplib','cryptography'])
"""
    result = subprocess.run([sys.executable, "-c", code], text=True, capture_output=True)
    assert result.returncode == 0, result.stderr


def test_migrated_handlers_only_adapt_transport_and_delegate() -> None:
    spec = importlib.util.find_spec("openscope.interfaces.api.routes.suppliers")
    assert spec is not None and spec.origin is not None
    tree = ast.parse(Path(spec.origin).read_text())
    router = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "router")
    selected = {
        "invite",
        "requests",
        "history",
        "redeliver",
        "revoke",
        "review",
        "portal_get",
        "portal_submit",
        "preview",
        "incorporate",
        "reverse",
        "upload",
        "withdraw",
        "files",
    }
    found = set()
    for function in router.body:
        if (
            not isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef))
            or function.name not in selected
        ):
            continue
        found.add(function.name)
        for node in ast.walk(ast.Module(body=function.body, type_ignores=[])):
            if isinstance(node, ast.Name):
                assert node.id not in {
                    "db",
                    "select",
                    "time",
                    "secrets",
                    "datetime",
                    "copy",
                    "event",
                }
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                assert node.func.attr not in {
                    "add",
                    "commit",
                    "flush",
                    "rollback",
                    "scalars",
                    "get_inventory",
                }
    assert found == selected
