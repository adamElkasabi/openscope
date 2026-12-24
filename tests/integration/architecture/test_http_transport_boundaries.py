"""HTTP DTOs have native, consumed owners without inward feedback or import-time composition."""

import ast
import importlib
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

from tests.support.contracts.compatibility import assert_deleted_module
from tests.support.contracts.transport_contracts import OWNERS, SOURCES, native_models

_PREFIX = "openscope.interfaces.api.schemas."
_ALLOWED = {
    "__future__",
    "datetime",
    "typing",
    "pydantic",
    "openscope.identity.domain.policies",
    "openscope.suppliers.domain.evidence_policy",
    "openscope.reporting.domain",
    _PREFIX + "disclosure",
}


def check_schema(source: str) -> None:
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom):
            assert not node.level and node.module in _ALLOWED
        elif isinstance(node, ast.Import):
            assert all(a.name in _ALLOWED for a in node.names)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id not in {"open", "__import__", "exec", "eval"}
        elif isinstance(node, ast.Attribute):
            assert node.attr not in {"__module__", "__qualname__"}


@pytest.mark.parametrize("owner", OWNERS)
def test_only_exact_dtos_and_inward_dependencies_in_each_native_owner(owner: str) -> None:
    module = importlib.import_module(_PREFIX + owner)
    assert module.__file__ is not None
    source = Path(module.__file__).read_text()
    check_schema(source)
    assert {n.name for n in ast.parse(source).body if isinstance(n, ast.ClassDef)} == set(
        OWNERS[owner]
    )


@pytest.mark.parametrize("name", [m + "." + n for m, ns in SOURCES.items() for n in ns])
def test_old_exports_are_actual_native_classes_not_subclasses_or_copies(name: str) -> None:
    assert_deleted_module(name.rsplit(".", 1)[0])
    model = native_models()[name]
    assert model.__module__ == _PREFIX + next(
        k for k, names in OWNERS.items() if model.__name__ in names
    )


@pytest.mark.parametrize("owner", OWNERS)
def test_cold_native_import_does_not_load_http_composition_or_adapters(owner: str) -> None:
    code = f"""
import importlib, sys
importlib.import_module({_PREFIX + owner!r})
assert not any(n == 'openscope.api' or n.startswith('openscope.api.') for n in sys.modules)
# Existing root facade dataset feedback is a Step 13 debt, not introduced by schemas.
assert {{n for n in sys.modules if n.startswith('openscope.infrastructure')}} <= {{
    'openscope.infrastructure', 'openscope.infrastructure.datasets',
    'openscope.infrastructure.files', 'openscope.infrastructure.files.factors',
    'openscope.infrastructure.datasets.factors',
}}
assert not any(n in sys.modules for n in (
    'fastapi', 'starlette', 'sqlalchemy', 'pyotp', 'cryptography', 'smtplib', 'anthropic',
))
"""
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    "source",
    [
        "from openscope.api.schemas import Meta",
        "from openscope.api.auth import Credentials",
        "from openscope.api.settings import Settings",
        "from sqlalchemy.orm import Session",
        "from fastapi import Request",
        "import os",
        "import smtplib",
        "import secrets",
        "import time",
        "from pathlib import Path",
        "from .disclosure import DisclosureOut",
        "open('file')",
        "__import__('os')",
        "exec('pass')",
        "eval('1')",
        "DTO.__module__ = 'openscope.api.schemas'",
    ],
)
def test_schema_guard_rejects_io_adapters_composition_and_fake_ownership(source: str) -> None:
    with pytest.raises(AssertionError):
        check_schema(source)


def test_production_consumers_do_not_import_legacy_dtos_and_core_has_no_http_feedback() -> None:
    spec = importlib.util.find_spec("openscope")
    assert spec is not None and spec.submodule_search_locations is not None
    root = Path(next(iter(spec.submodule_search_locations)))
    count = 0
    for path in root.rglob("*.py"):
        tree = ast.parse(path.read_text())
        if path.parent == root / "api":
            assert not {n.name for n in tree.body if isinstance(n, ast.ClassDef)} & {
                name for names in OWNERS.values() for name in names
            }
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom):
                continue
            if node.module in SOURCES:
                assert not {a.name for a in node.names} & set(SOURCES[node.module])
            if node.module == "openscope.api":
                assert "schemas" not in {a.name for a in node.names}
            if node.module and node.module.startswith("openscope.interfaces"):
                assert (
                    path.is_relative_to(root / "api")
                    or path.is_relative_to(root / "interfaces")
                    or path.is_relative_to(root / "composition")
                    or path.name == "__init__.py"
                    and path.parent in {root, root / "factors", root / "classify"}
                    or path == root / "bootstrap.py"  # Single explicit composition root, not core.
                )
                count += 1
    assert count >= 50  # explicit compatibility exports plus actual consumers


def test_schema_package_initializers_are_docstring_only() -> None:
    for name in ("openscope.interfaces", "openscope.interfaces.api", _PREFIX.rstrip(".")):
        module = importlib.import_module(name)
        assert module.__file__ is not None
        body = ast.parse(Path(module.__file__).read_text()).body
        assert len(body) == 1 and isinstance(body[0], ast.Expr)
        assert isinstance(body[0].value, ast.Constant)
