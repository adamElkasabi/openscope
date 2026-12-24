"""Per-owner purity, no implicit clock and cold-import checks for review extraction."""

import ast
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

_COMMON = {"__future__", "openscope.classify.domain.models"}
_ALLOWED = {
    "memory": _COMMON | {"re", "pydantic", "openscope.shared.reporting"},
    "review": _COMMON
    | {
        "collections.abc",
        "dataclasses",
        "datetime",
        "openscope.accounting.domain.models",
        "openscope.classify.domain.memory",
        "openscope.shared.errors",
        "openscope.shared.reporting",
    },
    "evaluation": _COMMON | {"collections", "collections.abc", "dataclasses"},
}


def _check(source: str, owner: str) -> None:
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom):
            assert not node.level
            assert node.module in _ALLOWED[owner]
        if isinstance(node, ast.Import):
            assert all(alias.name in _ALLOWED[owner] for alias in node.names)
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                assert node.func.id not in {"open", "__import__", "eval", "exec"}
            if isinstance(node.func, ast.Attribute):
                assert node.func.attr not in {"now", "utcnow", "today"}


@pytest.mark.parametrize("owner", _ALLOWED)
def test_each_review_policy_has_only_its_admitted_dependencies(owner: str) -> None:
    spec = importlib.util.find_spec(f"openscope.classify.domain.{owner}")
    assert spec is not None and spec.origin is not None
    _check(Path(spec.origin).read_text(), owner)


@pytest.mark.parametrize(
    "source",
    [
        "from pathlib import Path",
        "import csv",
        "import json",
        "from importlib import resources",
        "from openscope.interfaces.library.memory import SupplierMemory",
        "from openscope.interfaces.library.review import apply_review",
        "from openscope.classify.llm import LLMClassifier",
        "from openscope.infrastructure.files.classification_review import read_review_csv",
        "from fastapi import HTTPException",
        "from sqlalchemy import Session",
        "datetime.now()",
        "datetime.utcnow()",
        "date.today()",
        "open('memory.json')",
    ],
)
def test_review_guard_rejects_io_frameworks_facades_and_implicit_clocks(source: str) -> None:
    with pytest.raises(AssertionError):
        _check(source, "review")


@pytest.mark.parametrize(
    "module",
    [
        "openscope.classify.domain.memory",
        "openscope.classify.domain.review",
        "openscope.classify.domain.evaluation",
        "openscope.interfaces.library.memory",
        "openscope.interfaces.library.review",
        "openscope.interfaces.library.evaluation",
        "openscope.infrastructure.files.classification_memory",
        "openscope.infrastructure.files.classification_review",
        "openscope.infrastructure.files.classification_evaluation",
    ],
)
def test_each_review_boundary_can_be_imported_first_in_a_fresh_interpreter(module: str) -> None:
    spec = importlib.util.find_spec("openscope")
    assert spec is not None and spec.submodule_search_locations is not None
    source = Path(next(iter(spec.submodule_search_locations))).parent
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            f"import sys,importlib;sys.path.insert(0,{str(source)!r});"
            f"importlib.import_module({module!r})",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
