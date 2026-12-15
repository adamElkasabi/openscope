"""Canonical supplier byte/process adapters cannot depend on transport or persistence."""

import ast
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

_ALLOWED = {
    "__future__",
    "hashlib",
    "pathlib",
    "collections.abc",
    "typing",
    "os",
    "secrets",
    "subprocess",
    "tempfile",
    "cryptography.fernet",
    "openscope.suppliers.application.models",
}


def check_adapter(source: str) -> None:
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom):
            assert not node.level and node.module in _ALLOWED
        if isinstance(node, ast.Import):
            assert all(n.name in _ALLOWED for n in node.names)


@pytest.mark.parametrize("module", ["supplier_evidence", "supplier_scanner"])
def test_native_adapters_have_no_api_orm_or_concrete_settings_dependency(module: str) -> None:
    name = "openscope.infrastructure.files." + module
    spec = importlib.util.find_spec(name)
    assert spec is not None and spec.origin is not None
    check_adapter(Path(spec.origin).read_text())
    code = f"""
import importlib,sys
importlib.import_module({name!r})
assert not any(n=='openscope.api' or n.startswith('openscope.api.') for n in sys.modules)
assert not any(n in sys.modules for n in ['fastapi','sqlalchemy','smtplib'])
"""
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    "source",
    [
        "from openscope.api import db",
        "from fastapi import HTTPException",
        "import sqlalchemy",
        "from openscope.api.settings import Settings",
        "from openscope.api.service import Service",
        "import requests",
        "import smtplib",
        "from .legacy import scan",
    ],
)
def test_native_adapter_guard_rejects_outward_imports(source: str) -> None:
    with pytest.raises(AssertionError):
        check_adapter(source)


def test_evidence_only_adds_consumed_protocol_operations() -> None:
    spec = importlib.util.find_spec("openscope.suppliers.application.evidence")
    assert spec is not None and spec.origin is not None
    source = Path(spec.origin).read_text()
    calls = {ast.unparse(n.func) for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Call)}
    protocol = ast.parse(Path(spec.origin).with_name("evidence_ports.py").read_text())
    for cls in protocol.body:
        if isinstance(cls, ast.ClassDef) and cls.name in {"EvidenceStore", "EvidenceIO"}:
            for method in cls.body:
                if isinstance(method, ast.FunctionDef):
                    prefix = "deps.store." if cls.name == "EvidenceStore" else "deps.files."
                    if any(ast.unparse(d) == "property" for d in method.decorator_list):
                        assert prefix + method.name in source
                    else:
                        assert prefix + method.name in calls or "files." + method.name in calls


def test_api_file_helpers_and_worker_delegate_instead_of_copying_mechanics() -> None:
    spec = importlib.util.find_spec("openscope.api.supplier_evidence")
    assert spec is not None and spec.origin is not None
    tree = ast.parse(Path(spec.origin).read_text())
    calls = {ast.unparse(n.func) for n in ast.walk(tree) if isinstance(n, ast.Call)}
    assert {
        "file_adapter.validate_file",
        "file_adapter.decrypt_file",
        "scanner_adapter.configured_scanner",
        "scanner_adapter.scan",
    } <= calls
    assert (
        not {"subprocess.run", "tempfile.TemporaryDirectory", "os.open", "hashlib.sha256", "Path"}
        & calls
    )
