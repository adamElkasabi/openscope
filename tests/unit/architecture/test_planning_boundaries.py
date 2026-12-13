"""Planning owns pure models/math, never disclosure presentation or runtime adapters."""

import ast
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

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
    spec = importlib.util.find_spec("openscope")
    assert spec is not None and spec.submodule_search_locations is not None
    source = Path(next(iter(spec.submodule_search_locations))).parent
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            f"import sys,importlib;sys.path.insert(0,{str(source)!r});"
            f"importlib.import_module({module!r});"
            "assert not any(m in sys.modules for m in ['openscope.disclosure',"
            "'fastapi','sqlalchemy',"
            "'openscope.infrastructure.serialization.planning_targets'])",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_pathway_compatibility_is_only_exact_aliases() -> None:
    from openscope import pathway
    from openscope.planning.domain import models, pathways

    for name in pathway.__all__:
        canonical = getattr(models, name, None) or getattr(pathways, name)
        assert getattr(pathway, name) is canonical
    assert pathway.Scenario.__module__ == "openscope.planning.domain.models"
    assert pathway.run.__module__ == "openscope.planning.domain.pathways"
    tree = ast.parse(Path(pathway.__file__).read_text())
    assert not any(isinstance(node, (ast.ClassDef, ast.FunctionDef)) for node in ast.walk(tree))
