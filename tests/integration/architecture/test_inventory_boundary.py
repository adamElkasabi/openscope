"""Inventory policy uses explicit results, without adapters or legacy facades."""

import ast
import importlib.util
from pathlib import Path

import pytest

_ALLOWED = {
    "__future__",
    "math",
    "collections",
    "collections.abc",
    "typing",
    "openscope.accounting.domain",
    "openscope.accounting.domain.models",
    "openscope.factors.domain.models",
    "openscope.shared",
    "openscope.shared.errors",
    "openscope.shared.reporting",
}


def _check_inventory_source(source: str) -> None:
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom):
            assert not node.level
            modules = [node.module or ""]
        elif isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        else:
            modules = []
        for module in modules:
            assert module in _ALLOWED, module
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id not in {"open", "__import__", "eval", "exec"}


def test_inventory_is_one_direct_aggregation_class_with_no_new_port_or_wrapper() -> None:
    spec = importlib.util.find_spec("openscope.accounting.domain.inventory")
    assert spec is not None and spec.origin is not None
    source = Path(spec.origin).read_text()
    _check_inventory_source(source)
    assert [n.name for n in ast.parse(source).body if isinstance(n, ast.ClassDef)] == ["Inventory"]


@pytest.mark.parametrize(
    "source",
    [
        "from pathlib import Path",
        "import csv",
        "from importlib import resources",
        "from fastapi import HTTPException",
        "from sqlalchemy import Session",
        "from openscope.factors.domain.registry import FactorRegistry",
        "from openscope.infrastructure.datasets.factors import load_bundled_factors",
        "from openscope.inventory import Inventory",
        "from openscope import Inventory",
        "from openscope.energy import build",
        "from .models import EmissionResult",
        "open('results.csv')",
        "__import__('csv')",
    ],
)
def test_inventory_guard_rejects_loading_frameworks_and_outward_policy_imports(source: str) -> None:
    with pytest.raises(AssertionError):
        _check_inventory_source(source)


def test_all_production_inventory_consumers_import_the_canonical_class() -> None:
    spec = importlib.util.find_spec("openscope")
    assert spec is not None and spec.submodule_search_locations is not None
    root = Path(next(iter(spec.submodule_search_locations)))
    for path in root.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.ImportFrom):
                assert node.module != "openscope.inventory", path
                if node.module == "openscope":
                    assert not any(alias.name == "Inventory" for alias in node.names), path
