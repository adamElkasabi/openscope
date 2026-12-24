"""Planning owns pure models/math, never disclosure presentation or runtime adapters."""

import ast
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

from tests.support.contracts.compatibility import REMOVED, assert_deleted_module

_ALLOWED = {
    "__future__",
    "collections.abc",
    "dataclasses",
    "math",
    "random",
    "pydantic",
    "openscope.accounting.domain.inventory",
    "openscope.accounting.domain.models",
    "openscope.planning.domain.models",
    "openscope.planning.domain.target_models",
    "openscope.shared.reporting",
    "openscope.shared.validation",
}


def _check(source: str) -> None:
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom):
            assert not node.level and node.module in _ALLOWED
            assert all(alias.name != "Any" for alias in node.names)
        elif isinstance(node, ast.Import):
            assert all(alias.name in _ALLOWED for alias in node.names)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id not in {"open", "__import__", "eval", "exec"}


def test_planning_domain_is_direct_pure_code_without_empty_application_layers() -> None:
    spec = importlib.util.find_spec("openscope.planning")
    assert spec is not None and spec.submodule_search_locations is not None
    root = Path(next(iter(spec.submodule_search_locations)))
    assert not (root / "application").exists()
    for path in (root / "domain").glob("*.py"):
        _check(path.read_text())


@pytest.mark.parametrize(
    "source",
    [
        "from openscope.disclosure import Check",
        "import csv",
        "import json",
        "import io",
        "from pathlib import Path",
        "from fastapi import HTTPException",
        "from sqlalchemy import Session",
        "from openscope.infrastructure.serialization.planning_targets import to_json",
        "from openscope.pathway import Scenario",
        "from openscope.targets import build",
        "from typing import Any",
        "from .models import Scenario",
        "open('scenario.json')",
    ],
)
def test_planning_guard_rejects_disclosure_transport_io_and_facade_feedback(source: str) -> None:
    with pytest.raises(AssertionError):
        _check(source)


@pytest.mark.parametrize(
    "module",
    [
        "openscope.planning.domain.models",
        "openscope.planning.domain.pathways",
        "openscope.pathway",
    ],
)
def test_planning_imports_cold_without_disclosure_or_frameworks(module: str) -> None:
    if module in REMOVED:
        assert_deleted_module(module)
    else:
        code = f"""
import importlib,sys
importlib.import_module({module!r})
assert not any(n=='openscope.api' or n.startswith('openscope.api.') for n in sys.modules)
"""
        result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        assert result.returncode == 0, result.stderr


def test_pathway_compatibility_is_only_exact_aliases() -> None:
    assert_deleted_module("openscope.pathway")
    from openscope.planning.domain.pathways import run

    assert run.__module__ == "openscope.planning.domain.pathways"
