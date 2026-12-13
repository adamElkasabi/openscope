"""The pipeline admits one actual classifier operation, not a concrete SDK or file layer."""

import ast
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

_ALLOWED = {
    "__future__",
    "collections",
    "collections.abc",
    "dataclasses",
    "typing",
    "openscope.classify.application.ports",
    "openscope.classify.domain.memory",
    "openscope.classify.domain.models",
    "openscope.classify.domain.rules",
}


def _check(source: str) -> None:
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom):
            assert not node.level and node.module in _ALLOWED
            assert all(alias.name != "Any" for alias in node.names)
        if isinstance(node, ast.Import):
            assert all(alias.name in _ALLOWED for alias in node.names)
        if isinstance(node, ast.Name):
            assert node.id not in {"Any", "LLMClassifier"}
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id not in {"open", "__import__", "eval", "exec"}


def test_application_has_only_direct_orchestration_and_one_real_port() -> None:
    spec = importlib.util.find_spec("openscope.classify.application")
    assert spec is not None and spec.submodule_search_locations is not None
    for folder in spec.submodule_search_locations:
        paths = list(Path(folder).rglob("*.py"))
        assert {path.name for path in paths} == {"__init__.py", "ports.py", "classify_ledger.py"}
        for path in paths:
            _check(path.read_text())
        port = ast.parse((Path(folder) / "ports.py").read_text())
        (cls,) = [node for node in port.body if isinstance(node, ast.ClassDef)]
        assert cls.name == "Classifier"
        assert [node.name for node in cls.body if isinstance(node, ast.FunctionDef)] == ["classify"]


@pytest.mark.parametrize(
    "source",
    [
        "import csv",
        "from pathlib import Path",
        "from openscope.classify.llm import LLMClassifier",
        "from fastapi import HTTPException",
        "from openscope.infrastructure.ai.anthropic import LLMClassifier",
        "from openscope.classify.pipeline import classify_ledger",
        "from typing import Any",
        "from .ports import Classifier",
        "open('ledger.csv')",
    ],
)
def test_pipeline_guard_rejects_provider_files_facades_and_untyped_contracts(source: str) -> None:
    with pytest.raises(AssertionError):
        _check(source)


@pytest.mark.parametrize(
    "module",
    [
        "openscope.classify.application.ports",
        "openscope.classify.application.classify_ledger",
        "openscope.classify.pipeline",
    ],
)
def test_pipeline_boundaries_import_first(module: str) -> None:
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
