"""Persistence foundations must own schema/listeners without importing API or creating engines."""

import ast
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

_ALLOWED = {
    "__future__",
    "collections.abc",
    "datetime",
    "typing",
    "sqlalchemy",
    "sqlalchemy.engine",
    "sqlalchemy.orm",
    "openscope.infrastructure.persistence.sqlalchemy.models",
    "openscope.infrastructure.persistence.sqlalchemy.sessions",
}


def check_foundation(source: str) -> None:
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom):
            assert not node.level and node.module in _ALLOWED
        if isinstance(node, ast.Import):
            assert all(n.name in _ALLOWED for n in node.names)


@pytest.mark.parametrize("module", ["models", "sessions", "database", "rls"])
def test_native_foundations_have_no_transport_dependency_or_import_time_io(module: str) -> None:
    name = "openscope.infrastructure.persistence.sqlalchemy." + module
    spec = importlib.util.find_spec(name)
    assert spec is not None and spec.origin is not None
    check_foundation(Path(spec.origin).read_text())
    code = f"""
import importlib,sys
from unittest.mock import patch
with patch('sqlalchemy.create_engine',side_effect=AssertionError('import-time engine')):
    importlib.import_module({name!r})
assert not any(n=='openscope.api' or n.startswith('openscope.api.') for n in sys.modules)
assert not any(n in sys.modules for n in ['fastapi','smtplib','cryptography'])
"""
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    "source",
    [
        "from openscope.api import db",
        "from openscope.api.settings import Settings",
        "from openscope.api.service import Service",
        "import fastapi",
        "from openscope.api.rls import install",
        "from openscope.api.schemas import InventoryOut",
        "import smtplib",
        "from .legacy import Database",
    ],
)
def test_foundation_guard_rejects_outward_imports(source: str) -> None:
    with pytest.raises(AssertionError):
        check_foundation(source)


@pytest.mark.parametrize("module", ["db", "rls"])
def test_legacy_database_and_rls_modules_are_aliases_only(module: str) -> None:
    spec = importlib.util.find_spec("openscope.api." + module)
    assert spec is not None and spec.origin is not None
    tree = ast.parse(Path(spec.origin).read_text())
    assert not any(isinstance(n, (ast.FunctionDef, ast.ClassDef, ast.Call)) for n in ast.walk(tree))
    for node in tree.body:
        if isinstance(node, ast.ImportFrom):
            assert node.module is not None and node.module.startswith(
                "openscope.infrastructure.persistence.sqlalchemy."
            )
            assert all(n.name == n.asname for n in node.names)


def test_existing_pcaf_persistence_adapter_has_no_api_feedback() -> None:
    name = "openscope.infrastructure.persistence.pcaf_snapshots"
    spec = importlib.util.find_spec(name)
    assert spec is not None and spec.origin is not None
    for node in ast.walk(ast.parse(Path(spec.origin).read_text())):
        if isinstance(node, ast.ImportFrom):
            assert node.module is not None and not node.module.startswith("openscope.api")
    code = f"""
import importlib,sys
importlib.import_module({name!r})
assert not any(n=='openscope.api' or n.startswith('openscope.api.') for n in sys.modules)
assert 'fastapi' not in sys.modules
"""
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_fresh_native_pickle_uses_canonical_owner_without_importing_api() -> None:
    code = """
import pickle,sys
from openscope.infrastructure.persistence.sqlalchemy.models import Inventory
obj=Inventory(name='synthetic')
value=pickle.dumps(obj,protocol=4)
assert b'openscope.infrastructure.persistence.sqlalchemy.models' in value
assert b'openscope.api.db' not in value
assert type(pickle.loads(value)) is Inventory
assert not any(n=='openscope.api' or n.startswith('openscope.api.') for n in sys.modules)
"""
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
