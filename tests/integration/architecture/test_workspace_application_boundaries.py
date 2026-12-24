"""Workspace closure must be consumed inward, not a relocated monolith or API feedback loop."""

import ast
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

MODULES = [
    "ports",
    "callbacks",
    "errors",
    "analytics",
    "catalog",
    "inventories",
    "classification",
    "retention",
    "demo",
    "reporting",
]


def check_application(source: str) -> None:
    for node in ast.walk(ast.parse(source)):
        modules = (
            [node.module or ""]
            if isinstance(node, ast.ImportFrom)
            else [a.name for a in node.names]
            if isinstance(node, ast.Import)
            else []
        )
        for module in modules:
            assert not module.startswith(
                (
                    "openscope.api",
                    "openscope.interfaces",
                    "openscope.composition",
                    "openscope.infrastructure",
                    "sqlalchemy",
                    "fastapi",
                    "starlette",
                    "tempfile",
                    "anthropic",
                )
            )
        if isinstance(node, ast.ImportFrom):
            assert not node.level
        if isinstance(node, ast.ClassDef):
            assert node.name != "Workspace"
        if isinstance(node, ast.Name):
            assert node.id not in {"Settings", "Session", "HTTPException"}
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            assert node.func.attr not in {"read_bytes", "read_text", "unlink", "open"}


@pytest.mark.parametrize("module", MODULES)
def test_native_workspace_application_has_cold_inward_imports(module: str) -> None:
    name = "openscope.workspace.application." + module
    spec = importlib.util.find_spec(name)
    assert spec is not None and spec.origin is not None
    check_application(Path(spec.origin).read_text())
    code = f"""
import importlib,sys
importlib.import_module({name!r})
assert not any(n=='openscope.api' or n.startswith('openscope.api.') for n in sys.modules)
# Root compatibility imports these existing adapters before any child can import.
# No extra adapter may be pulled in by the native application; Step 13 closes root.
allowed = {{'openscope.infrastructure','openscope.infrastructure.datasets',
'openscope.infrastructure.files','openscope.infrastructure.files.factors',
'openscope.infrastructure.datasets.factors'}}
assert {{n for n in sys.modules if n.startswith('openscope.infrastructure')}} <= allowed
assert not any(n in sys.modules for n in ['sqlalchemy','fastapi','anthropic','cryptography'])
"""
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    "source",
    [
        "from openscope.interfaces.api.workspace.composition import Workspace, create_workspace",
        "import sqlalchemy",
        "from openscope.infrastructure.files import workspace_uploads",
        "from openscope.api.settings import Settings",
        "import fastapi",
        "from .ports import InventoryRow",
        "path.read_bytes()",
    ],
)
def test_workspace_guard_rejects_outward_feedback_and_ambient_io(source: str) -> None:
    with pytest.raises(AssertionError):
        check_application(source)


def test_service_and_router_have_no_remaining_sql_or_session_mutation_implementation() -> None:
    for module in [
        "openscope.interfaces.api.workspace.composition",
        "openscope.bootstrap",
        *[
            "openscope.interfaces.api.workspace." + feature
            for feature in [
                "catalog",
                "inventories",
                "classification",
                "reporting",
                "demo",
                "retention",
            ]
        ],
    ]:
        spec = importlib.util.find_spec(module)
        assert spec is not None and spec.origin is not None
        calls = {
            ast.unparse(n.func)
            for n in ast.walk(ast.parse(Path(spec.origin).read_text()))
            if isinstance(n, ast.Call)
        }
        assert not calls & {
            "select",
            "func.count",
            "func.sum",
            "session.scalar",
            "session.scalars",
            "session.execute",
            "session.get",
            "session.add",
            "session.delete",
            "session.merge",
            "session.commit",
            "session.flush",
        }
    from openscope.infrastructure.files import workspace_uploads as service__workspace_uploads
    from openscope.infrastructure.files.workspace_uploads import _save_upload
    from openscope.workspace.application import errors as service__errors
    from openscope.workspace.application.errors import NotFound

    assert service__errors.NotFound is NotFound
    assert service__workspace_uploads._save_upload is _save_upload


@pytest.mark.parametrize(
    "module",
    [
        "openscope.infrastructure.persistence.sqlalchemy.workspace",
        "openscope.infrastructure.files.workspace_uploads",
    ],
)
def test_workspace_adapters_import_without_api_or_import_time_engine(module: str) -> None:
    code = f"""
import sys,importlib
from unittest.mock import patch
with patch('sqlalchemy.create_engine',side_effect=AssertionError('import IO')):
    importlib.import_module({module!r})
assert not any(n=='openscope.api' or n.startswith('openscope.api.') for n in sys.modules)
assert 'fastapi' not in sys.modules
"""
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
