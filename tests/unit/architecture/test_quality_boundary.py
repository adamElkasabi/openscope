"""Quality remains a direct pure accounting function, not an adapter/shared layer."""

import ast
import importlib.util
from pathlib import Path

import pytest

_ALLOWED = {
    "__future__",
    "collections.abc",
    "openscope.accounting.domain.models",
    "openscope.factors.domain.models",
    "openscope.shared.reporting",
}


def _check_quality_source(source: str) -> None:
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules = [name.name for name in node.names]
        elif isinstance(node, ast.ImportFrom):
            assert not node.level
            modules = [node.module or ""]
        else:
            modules = []
        for module in modules:
            assert module in _ALLOWED, module
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id not in {"open", "__import__", "eval", "exec"}


def test_quality_source_depends_only_on_values_and_iterables() -> None:
    spec = importlib.util.find_spec("openscope.accounting.domain.quality")
    assert spec is not None and spec.origin is not None
    source = Path(spec.origin).read_text()
    _check_quality_source(source)
    tree = ast.parse(source)
    assert not any(isinstance(node, ast.ClassDef) for node in ast.walk(tree))
    assert {node.name for node in tree.body if isinstance(node, ast.FunctionDef)} == {
        "score",
        "weighted_score",
    }


@pytest.mark.parametrize(
    "source",
    [
        "from pathlib import Path",
        "import csv",
        "from fastapi import HTTPException",
        "from sqlalchemy import Session",
        "from openscope import quality",
        "from openscope.quality import score",
        "from openscope.interfaces.library.calculator import Calculator",
        "from openscope.infrastructure.datasets.factors import load_bundled_factors",
        "from .models import EmissionResult",
        "open('scores.json')",
        "__import__('csv')",
    ],
)
def test_quality_guard_rejects_outward_dependencies(source: str) -> None:
    with pytest.raises(AssertionError):
        _check_quality_source(source)
