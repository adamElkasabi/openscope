"""Attribution and estimation cannot feed back into schemas, FX, persistence or I/O."""

import ast
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest


def _check(source: str) -> None:
    allowed = {"collections.abc", "typing", "openscope.pcaf.domain.valuation"}
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom):
            assert not node.level and node.module in allowed
            assert all(alias.name != "Any" for alias in node.names)
        elif isinstance(node, ast.Import):
            assert all(alias.name in allowed for alias in node.names)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id not in {"open", "__import__", "eval", "exec"}


@pytest.mark.parametrize("name", ["attribution", "estimation"])
def test_method_policies_are_cold_framework_free_modules(name: str) -> None:
    module = f"openscope.pcaf.domain.{name}"
    spec = importlib.util.find_spec(module)
    assert spec is not None and spec.origin is not None
    _check(Path(spec.origin).read_text())
    source = Path(spec.origin).parents[3]
    code = (
        f"import sys,importlib;sys.path.insert(0,{str(source)!r});"
        "import openscope.pcaf;before=set(sys.modules);"
        f"importlib.import_module({module!r});"
        "assert not any(m in set(sys.modules)-before for m in ['pydantic','fastapi','sqlalchemy']);"
        "assert not any(m in sys.modules for m in ['sqlalchemy','fastapi',"
        "'openscope.pcaf.schemas.v2','openscope.pcaf._v2','openscope.pcaf_v2'])"
    )
    result = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    "source",
    [
        "from openscope.pcaf.schemas.v2 import Included",
        "from openscope.pcaf._v2 import calculate",
        "from openscope.pcaf_v2 import method_values",
        "from openscope.pcaf import Portfolio",
        "from openscope.api.db import PortfolioRow",
        "from pydantic import BaseModel",
        "from fastapi import HTTPException",
        "from sqlalchemy import Session",
        "from pathlib import Path",
        "from typing import Any",
        "import json",
        "open('factors.json')",
    ],
)
def test_method_policy_guard_rejects_schemas_calculator_frameworks_and_io(source: str) -> None:
    with pytest.raises(AssertionError):
        _check(source)
