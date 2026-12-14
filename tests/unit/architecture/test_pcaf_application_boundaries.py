"""PCAF workflows depend on consumer ports, never concrete stores, files or HTTP."""

import ast
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest


def _check(source: str) -> None:
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom):
            assert not node.level and node.module is not None
            assert (
                node.module in {"__future__", "typing"}
                or node.module.startswith(
                    (
                        "openscope.pcaf.application",
                        "openscope.pcaf.domain",
                        "openscope.pcaf.schemas",
                    )
                )
                or node.module == "openscope.pcaf.dispatch"
            )
        elif isinstance(node, ast.Import):
            raise AssertionError("Application imports must identify explicit owners")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id not in {"open", "__import__", "eval", "exec"}


@pytest.mark.parametrize(
    "name", ["calculate_portfolio", "calculate_exposure", "method_values", "snapshots", "ports"]
)
def test_application_owners_have_no_concrete_adapter_or_framework_feedback(name: str) -> None:
    spec = importlib.util.find_spec(f"openscope.pcaf.application.{name}")
    assert spec is not None and spec.origin is not None
    _check(Path(spec.origin).read_text())
    source = Path(spec.origin).parents[3]
    code = (
        f"import sys,importlib;sys.path.insert(0,{str(source)!r});"
        f"importlib.import_module('openscope.pcaf.application.{name}');"
        "assert not any(m in sys.modules for m in ['fastapi','sqlalchemy',"
        "'openscope.infrastructure.files.pcaf_templates',"
        "'openscope.infrastructure.persistence.pcaf_snapshots','openscope.pcaf._v2'])"
    )
    result = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    "source",
    [
        "from openscope.infrastructure.files.pcaf_templates import templates",
        "from openscope.infrastructure.persistence.pcaf_snapshots import SqlAlchemySnapshotStore",
        "from openscope.api.db import PortfolioRow",
        "from openscope.api.extensions import check_frozen_valuations",
        "from openscope.pcaf._v2 import calculate",
        "from openscope.pcaf_v2 import Portfolio",
        "from fastapi import HTTPException",
        "from sqlalchemy.orm import Session",
        "from pathlib import Path",
        "import json",
        "open('portfolio.json')",
    ],
)
def test_application_guard_rejects_transport_persistence_files_and_shims(source: str) -> None:
    with pytest.raises(AssertionError):
        _check(source)


def test_compatibility_calculators_are_exact_aliases_to_canonical_owners() -> None:
    from openscope import pcaf_v2
    from openscope.infrastructure.files.pcaf_templates import templates
    from openscope.pcaf import _v2
    from openscope.pcaf.application.calculate_portfolio import calculate
    from openscope.pcaf.application.method_values import method_values
    from openscope.pcaf.domain.coverage import coverage_matrix

    assert _v2.calculate is pcaf_v2.calculate is calculate
    assert _v2.method_values is pcaf_v2.method_values is method_values
    assert _v2.templates is pcaf_v2.templates is templates
    assert _v2.coverage_matrix is pcaf_v2.coverage_matrix is coverage_matrix
    for module in [_v2, pcaf_v2]:
        assert module.__file__ is not None
        tree = ast.parse(Path(module.__file__).read_text())
        assert not any(isinstance(n, (ast.FunctionDef, ast.ClassDef)) for n in ast.walk(tree))
