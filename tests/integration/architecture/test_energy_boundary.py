"""Energy policy depends only on accounting results and shared reporting values."""

import ast
import importlib.util
from pathlib import Path

import pytest

_ALLOWED = {
    "__future__",
    "collections",
    "dataclasses",
    "math",
    "openscope.accounting.domain.inventory",
    "openscope.shared.reporting",
}


def _check(source: str) -> None:
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom):
            assert not node.level
            assert node.module in _ALLOWED
        if isinstance(node, ast.Import):
            assert all(alias.name in _ALLOWED for alias in node.names)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id not in {"open", "__import__", "eval", "exec"}


def test_energy_policy_has_no_outward_or_io_imports() -> None:
    spec = importlib.util.find_spec("openscope.accounting.domain.energy")
    assert spec is not None and spec.origin is not None
    _check(Path(spec.origin).read_text())


@pytest.mark.parametrize(
    "source",
    [
        "from pathlib import Path",
        "from importlib import resources",
        "import csv",
        "from openscope.energy import GridMix",
        "from openscope.disclosure import build",
        "from fastapi import HTTPException",
        "from sqlalchemy import Session",
        "from .inventory import Inventory",
        "open('energy.csv')",
        "__import__('csv')",
    ],
)
def test_energy_guard_rejects_files_frameworks_and_facades(source: str) -> None:
    with pytest.raises(AssertionError):
        _check(source)


def test_production_energy_consumers_use_canonical_exports() -> None:
    spec = importlib.util.find_spec("openscope")
    assert spec is not None and spec.submodule_search_locations is not None
    for folder in spec.submodule_search_locations:
        for path in Path(folder).rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text())):
                if isinstance(node, ast.ImportFrom):
                    assert node.module != "openscope.energy", path
