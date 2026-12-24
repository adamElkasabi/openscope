"""Supplier allocation policy cannot depend on API, HTTP, ORM or ambient I/O."""

import ast
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

from tests.support.contracts.compatibility import assert_deleted_module

_ALLOWED = {
    "__future__",
    "hashlib",
    "json",
    "collections.abc",
    "datetime",
    "dataclasses",
    "enum",
    "typing",
    "openscope.accounting.domain.models",
    "openscope.suppliers.domain.models",
    "openscope.suppliers.domain.ports",
}


def check_policy(source: str) -> None:
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom):
            assert not node.level and node.module in _ALLOWED
        elif isinstance(node, ast.Import):
            assert all(alias.name in _ALLOWED for alias in node.names)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id not in {"open", "__import__", "eval", "exec"}
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            assert node.func.attr not in {"now", "today", "utcnow"}


def test_supplier_package_has_only_approved_policy_owners() -> None:
    spec = importlib.util.find_spec("openscope.suppliers")
    assert spec is not None and spec.submodule_search_locations is not None
    root = Path(next(iter(spec.submodule_search_locations)))
    assert {str(p.relative_to(root)) for p in root.rglob("*.py")} == {
        "__init__.py",
        "domain/__init__.py",
        "domain/models.py",
        "domain/ports.py",
        "domain/allocation.py",
        "domain/evidence_policy.py",
        "application/__init__.py",
        "application/commands.py",
        "application/evidence.py",
        "application/evidence_ports.py",
        "application/models.py",
        "application/ports.py",
        "application/requests.py",
        "application/submissions.py",
        "application/incorporation.py",
    }
    check_policy((root / "__init__.py").read_text())
    for path in (root / "domain").rglob("*.py"):
        check_policy(path.read_text())


@pytest.mark.parametrize(
    "source",
    [
        "from openscope.api.supplier_inventory import Allocation",
        "from openscope.api import db",
        "from openscope.interfaces.api.workspace.composition import Workspace, create_workspace",
        "from openscope.api.settings import Settings",
        "from fastapi import HTTPException",
        "from sqlalchemy.orm import Session",
        "import smtplib",
        "import secrets",
        "import time",
        "from pathlib import Path",
        "import socket",
        "import os",
        "import requests",
        "from .ports import AllocationInput",
        "open('evidence')",
        "__import__('socket')",
        "eval('1')",
        "exec('pass')",
        "date.today()",
        "datetime.now()",
    ],
)
def test_policy_guard_rejects_transport_persistence_and_ambient_io(source: str) -> None:
    with pytest.raises(AssertionError):
        check_policy(source)


@pytest.mark.parametrize(
    "module",
    [
        "openscope.suppliers",
        "openscope.suppliers.domain",
        "openscope.suppliers.domain.models",
        "openscope.suppliers.domain.ports",
        "openscope.suppliers.domain.allocation",
    ],
)
def test_cold_supplier_policy_import_loads_no_adapter(module: str) -> None:
    code = f"""
import importlib,sys
importlib.import_module({module!r})
assert not any(n == 'openscope.api' or n.startswith('openscope.api.') for n in sys.modules)
assert not any(n in sys.modules for n in ['fastapi','sqlalchemy','smtplib','cryptography'])
"""
    result = subprocess.run([sys.executable, "-c", code], text=True, capture_output=True)
    assert result.returncode == 0, result.stderr


def test_api_delegates_and_does_not_copy_policy_implementation() -> None:
    assert_deleted_module("openscope.api.supplier_inventory")
    from openscope.infrastructure.persistence.sqlalchemy import supplier_workflows

    assert (
        vars(supplier_workflows)["plan_allocation"].__module__
        == "openscope.suppliers.domain.allocation"
    )


def test_supplier_shared_support_has_no_imports_from_test_modules() -> None:
    root = Path(__file__).parents[2]
    assert not list(root.glob("test_*.py"))
    assert not list(root.glob("support_*.py"))
    paths = [*(root / "support").rglob("*.py"), *(root / "integration").rglob("*.py")]
    assert paths
    for path in paths:
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.ImportFrom):
                assert not any(part.startswith("test_") for part in (node.module or "").split("."))
            elif isinstance(node, ast.Import):
                assert not any(
                    part.startswith("test_")
                    for alias in node.names
                    for part in alias.name.split(".")
                )
