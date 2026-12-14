"""Versioned PCAF schemas stay independent of calculators, files, persistence and HTTP."""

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
    "pydantic_core",
    "openscope.pcaf.domain.models",
    "openscope.pcaf.domain.coverage",
    "openscope.pcaf.domain.valuation",
    "collections.abc",
    "openscope.pcaf.schemas._compat",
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


def test_pcaf_schema_and_value_modules_are_pure_and_version_explicit() -> None:
    spec = importlib.util.find_spec("openscope.pcaf")
    assert spec is not None and spec.submodule_search_locations is not None
    root = Path(next(iter(spec.submodule_search_locations)))
    for folder in ["schemas", "domain"]:
        for path in (root / folder).glob("*.py"):
            _check(path.read_text())
    assert {path.name for path in (root / "schemas").glob("*.py")} == {
        "__init__.py",
        "v1.py",
        "v2.py",
        "_compat.py",
    }


@pytest.mark.parametrize(
    "source",
    [
        "from openscope.pcaf_v2 import Portfolio",
        "from openscope.pcaf import Portfolio",
        "from openscope.pcaf._v2 import calculate",
        "from openscope.pcaf.dispatch import calculate",
        "from openscope.api.db import PortfolioRow",
        "from fastapi import HTTPException",
        "from sqlalchemy import Session",
        "from pathlib import Path",
        "import json",
        "from typing import Any",
        "from .v1 import Portfolio",
        "open('portfolio.json')",
    ],
)
def test_schema_guard_rejects_facade_feedback_calculators_transport_and_io(source: str) -> None:
    with pytest.raises(AssertionError):
        _check(source)


@pytest.mark.parametrize(
    "module",
    [
        "openscope.pcaf.schemas.v1",
        "openscope.pcaf.schemas.v2",
        "openscope.pcaf.domain.models",
        "openscope.pcaf.domain.valuation",
    ],
)
def test_schemas_import_cold_without_v2_calculator_templates_or_frameworks(module: str) -> None:
    spec = importlib.util.find_spec("openscope")
    assert spec is not None and spec.submodule_search_locations is not None
    source = Path(next(iter(spec.submodule_search_locations))).parent
    code = (
        f"import sys,importlib;sys.path.insert(0,{str(source)!r});"
        f"importlib.import_module({module!r});"
        "assert not any(m in sys.modules for m in ['openscope.pcaf._v2',"
        "'openscope.pcaf_v2','openscope.api.extensions','fastapi','sqlalchemy'])"
    )
    result = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    "first",
    [
        "openscope.pcaf",
        "openscope.pcaf_v2",
        "openscope.pcaf.schemas.v2",
        "openscope.pcaf.dispatch",
    ],
)
def test_version_import_orders_keep_exact_legacy_alias_identity(first: str) -> None:
    spec = importlib.util.find_spec("openscope")
    assert spec is not None and spec.submodule_search_locations is not None
    source = Path(next(iter(spec.submodule_search_locations))).parent
    code = (
        f"import sys,importlib;sys.path.insert(0,{str(source)!r});"
        f"importlib.import_module({first!r});from openscope import pcaf,pcaf_v2;"
        "from openscope.pcaf.schemas import v1,v2;"
        "assert pcaf.Portfolio is v1.Portfolio;assert pcaf_v2.Portfolio is v2.Portfolio;"
        "assert v1.Portfolio.__module__=='openscope.pcaf.schemas.v1';"
        "assert v2.Portfolio.__module__=='openscope.pcaf.schemas.v2'"
    )
    result = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_old_v2_module_has_no_duplicate_models_or_calculators() -> None:
    import openscope.pcaf_v2 as legacy

    tree = ast.parse(Path(legacy.__file__).read_text())
    assert not any(isinstance(node, (ast.ClassDef, ast.FunctionDef)) for node in ast.walk(tree))


def test_http_schema_and_dispatch_use_canonical_owners() -> None:
    spec = importlib.util.find_spec("openscope")
    assert spec is not None and spec.submodule_search_locations is not None
    path = Path(next(iter(spec.submodule_search_locations))) / "pcaf/application/snapshots.py"
    tree = ast.parse(path.read_text())
    assert any(
        isinstance(node, ast.ImportFrom) and node.module == "openscope.pcaf.dispatch"
        for node in ast.walk(tree)
    )
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            assert node.module != "openscope.pcaf_v2"
            if node.module == "openscope":
                assert all(alias.name not in {"pcaf", "pcaf_v2"} for alias in node.names)


def _check_valuation(source: str) -> None:
    _check(source)
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom):
            assert node.module in {"collections.abc", "datetime", "typing"}
        elif isinstance(node, ast.Import):
            assert all(
                alias.name in {"collections.abc", "datetime", "typing"} for alias in node.names
            )


def test_valuation_policy_has_only_standard_library_imports() -> None:
    spec = importlib.util.find_spec("openscope.pcaf.domain.valuation")
    assert spec is not None and spec.origin is not None
    _check_valuation(Path(spec.origin).read_text())


@pytest.mark.parametrize(
    "source",
    [
        "from openscope.pcaf.schemas.v2 import Valuation",
        "from pydantic import BaseModel",
        "from openscope.pcaf._v2 import calculate",
        "from openscope.api.db import PortfolioRow",
        "from pathlib import Path",
        "open('rates.json')",
    ],
)
def test_valuation_guard_rejects_schema_framework_calculator_and_io(source: str) -> None:
    with pytest.raises(AssertionError):
        _check_valuation(source)
