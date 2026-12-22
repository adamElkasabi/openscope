"""Classification values/rules stay independent of files, providers and workflows."""

import ast
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

_ALLOWED = {
    "__future__",
    "datetime",
    "enum",
    "typing",
    "pydantic",
    "re",
    "dataclasses",
    "openscope.shared.reporting",
    "openscope.classify.domain.models",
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


def test_classification_domain_has_only_the_explicit_models_and_rule_policy() -> None:
    spec = importlib.util.find_spec("openscope.classify.domain")
    assert spec is not None and spec.submodule_search_locations is not None
    for folder in spec.submodule_search_locations:
        paths = list(Path(folder).rglob("*.py"))
        assert {p.name for p in paths} == {
            "__init__.py",
            "models.py",
            "rules.py",
            "memory.py",
            "review.py",
            "evaluation.py",
        }
        for path in paths:
            # New memory/review/evaluation files have stricter per-owner guards.
            if path.name in {"__init__.py", "models.py", "rules.py"}:
                _check(path.read_text())


@pytest.mark.parametrize(
    "source",
    [
        "import csv",
        "from pathlib import Path",
        "from importlib import resources",
        "from openscope.classify.models import LedgerLine",
        "from openscope.interfaces.library.rules import RuleSet",
        "from openscope.classify.llm import LLMClassifier",
        "from openscope.classify.pipeline import classify_ledger",
        "from openscope.interfaces.library.memory import SupplierMemory",
        "from openscope.infrastructure.files.classification_rules import load_rule_csv",
        "from fastapi import HTTPException",
        "from sqlalchemy import Session",
        "from .models import LedgerLine",
        "open('rules.csv')",
        "__import__('csv')",
    ],
)
def test_classification_guard_rejects_adapters_facades_and_workflows(source: str) -> None:
    with pytest.raises(AssertionError):
        _check(source)


def test_production_consumers_do_not_use_legacy_model_or_rule_loaders() -> None:
    spec = importlib.util.find_spec("openscope")
    assert spec is not None and spec.submodule_search_locations is not None
    root = Path(next(iter(spec.submodule_search_locations)))
    for path in root.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.ImportFrom):
                assert node.module != "openscope.classify.models", path
                if node.module == "openscope.interfaces.library.rules":
                    assert path == root / "classify/__init__.py"
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                assert not (node.value.id == "cl" and node.attr == "RuleSet"), path


@pytest.mark.parametrize(
    "module",
    [
        "openscope.infrastructure.files.classification_rules",
        "openscope.infrastructure.datasets.classification_rules",
        "openscope.classify.domain.models",
        "openscope.classify.domain.rules",
        "openscope.interfaces.library.rules",
    ],
)
def test_each_rule_boundary_imports_first_in_a_fresh_interpreter(module: str) -> None:
    spec = importlib.util.find_spec("openscope")
    assert spec is not None and spec.submodule_search_locations is not None
    source = Path(next(iter(spec.submodule_search_locations))).parent
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            f"import sys, importlib; sys.path.insert(0, {str(source)!r}); "
            f"importlib.import_module({module!r})",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
