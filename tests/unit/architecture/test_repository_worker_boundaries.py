"""Native repositories/workers must be consumed, inward, and import-side-effect free."""

import ast
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest
from support_step13 import assert_deleted_module

_MODULES = ["identity", "identity_security", "suppliers", "outbox", "scanning"]


def check_repository_source(source: str) -> None:
    for n in ast.walk(ast.parse(source)):
        modules = (
            [n.module or ""]
            if isinstance(n, ast.ImportFrom)
            else [a.name for a in n.names]
            if isinstance(n, ast.Import)
            else []
        )
        for module in modules:
            assert not module.startswith(
                (
                    "openscope.api",
                    "openscope.interfaces",
                    "openscope.composition",
                    "fastapi",
                    "starlette",
                    "smtplib",
                )
            )
        if isinstance(n, ast.ImportFrom):
            assert not n.level
        if isinstance(n, ast.Name):
            assert n.id not in {"Settings", "Workspace", "HTTPException", "ModuleType"}


@pytest.mark.parametrize("module", _MODULES)
def test_native_repository_and_worker_imports_are_inward_and_cold(module: str) -> None:
    name = "openscope.infrastructure.persistence.sqlalchemy." + module
    spec = importlib.util.find_spec(name)
    assert spec is not None and spec.origin is not None
    check_repository_source(Path(spec.origin).read_text())
    code = f"""
import sys,importlib
from unittest.mock import patch
with patch('sqlalchemy.create_engine',side_effect=AssertionError('import-time IO')):
    importlib.import_module({name!r})
assert not any(n=='openscope.api' or n.startswith('openscope.api.') for n in sys.modules)
assert not any(n in sys.modules for n in ['fastapi','starlette','smtplib','cryptography'])
"""
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    "source",
    [
        "from openscope.api import db",
        "from openscope.api.settings import Settings",
        "from openscope.interfaces.api.workspace.composition import Workspace, create_workspace",
        "import fastapi",
        "import smtplib",
        "from .models import User",
        "from starlette.responses import Response",
    ],
)
def test_repository_guard_rejects_transport_config_and_feedback(source: str) -> None:
    with pytest.raises(AssertionError):
        check_repository_source(source)


def test_api_facades_inherit_actual_native_query_implementations() -> None:
    from openscope.infrastructure.persistence.sqlalchemy.identity import IdentityRepository
    from openscope.infrastructure.persistence.sqlalchemy.identity_stores import (
        IdentityStore as IdentityStore,
    )
    from openscope.infrastructure.persistence.sqlalchemy.supplier_workflows import (
        SupplierEvidenceStore as SupplierEvidenceStore,
    )
    from openscope.infrastructure.persistence.sqlalchemy.supplier_workflows import (
        SupplierStore as SupplierStore,
    )
    from openscope.infrastructure.persistence.sqlalchemy.suppliers import (
        SupplierEvidenceRepository,
        SupplierRepository,
    )

    for facade, native in [
        (IdentityStore, IdentityRepository),
        (SupplierStore, SupplierRepository),
        (SupplierEvidenceStore, SupplierEvidenceRepository),
    ]:
        assert issubclass(facade, native)
        for name, member in vars(native).items():
            if callable(member) and not name.startswith("_"):
                assert getattr(facade, name) is member, name


@pytest.mark.parametrize(
    "module,call",
    [
        ("identity_security", "outbox.deliver_mail"),
        ("supplier_evidence", "scanning.scan_evidence"),
    ],
)
def test_legacy_worker_is_composition_not_another_sql_implementation(
    module: str, call: str
) -> None:
    assert_deleted_module("openscope.api." + module)
    from openscope.infrastructure.workers import mail, scanning

    value = mail if module == "identity_security" else scanning
    assert value.__file__ is not None
    tree = ast.parse(Path(value.__file__).read_text())
    calls = {ast.unparse(n.func) for n in ast.walk(tree) if isinstance(n, ast.Call)}
    assert call in calls
    assert not calls & {
        "select",
        "session.commit",
        "session.flush",
        "session.execute",
        "session.get",
        "session.add",
    }
