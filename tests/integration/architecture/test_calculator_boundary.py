"""The calculator consumes values/readers and never loads or wraps an application."""

import ast
import importlib.util
from pathlib import Path

import pytest

_ALLOWED = {
    "__future__",
    "math",
    "collections",
    "collections.abc",
    "dataclasses",
    "openscope.accounting.domain",
    "openscope.accounting.domain.models",
    "openscope.accounting.domain.ports",
    "openscope.factors.domain.edition",
    "openscope.factors.domain.models",
    "openscope.shared",
    "openscope.shared.errors",
    "openscope.shared.gwp",
    "openscope.shared.money",
    "openscope.shared.reporting",
}


def _check_calculator_source(source: str) -> None:
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom):
            assert not node.level
            modules = [node.module or ""]
        elif isinstance(node, ast.Import):
            modules = [value.name for value in node.names]
        else:
            modules = []
        for module in modules:
            assert module in _ALLOWED, module
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id not in {"open", "__import__", "eval", "exec"}


def test_calculator_source_requires_only_explicit_values_and_reader() -> None:
    spec = importlib.util.find_spec("openscope.accounting.domain.calculator")
    assert spec is not None and spec.origin is not None
    source = Path(spec.origin).read_text()
    _check_calculator_source(source)
    assert {node.name for node in ast.parse(source).body if isinstance(node, ast.ClassDef)} == {
        "Calculator",
        "CalculationError",
        "BatchResult",
    }


@pytest.mark.parametrize(
    "source",
    [
        "from pathlib import Path",
        "import csv",
        "from importlib import resources",
        "from fastapi import HTTPException",
        "from sqlalchemy import Session",
        "from openscope.factors import FactorRegistry",
        "from openscope.factors.domain.registry import FactorRegistry",
        "from openscope.infrastructure.datasets.factors import load_bundled_factors",
        "from openscope.interfaces.library.calculator import Calculator",
        "from openscope import Calculator",
        "from .models import ActivityRecord",
        "open('factors.csv')",
        "__import__('csv')",
    ],
)
def test_calculator_guard_rejects_files_frameworks_concrete_registry_and_facades(
    source: str,
) -> None:
    with pytest.raises(AssertionError):
        _check_calculator_source(source)


def test_production_edges_use_canonical_calculator_except_public_convenience_facade() -> None:
    spec = importlib.util.find_spec("openscope")
    assert spec is not None and spec.submodule_search_locations is not None
    root = Path(next(iter(spec.submodule_search_locations)))
    for path in root.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if not isinstance(node, ast.ImportFrom):
                continue
            if node.module == "openscope.interfaces.library.calculator":
                assert path == root / "__init__.py"
                assert [alias.name for alias in node.names] == ["Calculator"]
            if node.module == "openscope":
                assert not any(
                    alias.name in {"Calculator", "BatchResult", "CalculationError"}
                    for alias in node.names
                )
