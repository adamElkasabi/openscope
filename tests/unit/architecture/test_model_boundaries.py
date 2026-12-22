"""Static source boundaries for the migrated reporting, factor and accounting values.

Package initializers outside the migrated slice are not asserted to be lightweight.
These checks enforce source dependency direction, not arbitrary side-effect freedom.
"""

import ast
import importlib.util
from pathlib import Path
from typing import Literal

import pytest

Layer = Literal["factor", "accounting"]
_STDLIB = frozenset({"__future__", "datetime", "enum", "typing"})
_MODEL_NAMES = frozenset(
    {
        "ActivityRecord",
        "CalculationMethod",
        "EmissionFactor",
        "EmissionResult",
        "EnergySource",
        "FactorStatus",
        "Scope",
        "Scope2Method",
        "Scope3Category",
    }
)


def _check_model_source(source: str, layer: Layer) -> None:
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom):
            assert node.level == 0, "Use explicit canonical imports"
            modules = [node.module or ""]
        elif isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        else:
            modules = []
        for module in modules:
            assert (
                module in _STDLIB
                or module == "pydantic"
                or module.startswith("openscope.shared.")
                or (layer == "accounting" and module == "openscope.factors.domain.models")
            ), (layer, module)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id not in {"open", "__import__", "eval", "exec"}


@pytest.mark.parametrize(
    ("module", "layer"),
    [
        ("openscope.factors.domain", "factor"),
        ("openscope.accounting.domain", "accounting"),
    ],
)
def test_domain_model_packages_depend_only_inward(module: str, layer: Layer) -> None:
    spec = importlib.util.find_spec(module)
    assert spec is not None and spec.submodule_search_locations is not None
    for location in spec.submodule_search_locations:
        for path in Path(location).rglob("*.py"):
            if path.name in {"models.py", "__init__.py"}:
                _check_model_source(path.read_text(), layer)


@pytest.mark.parametrize("layer", ["factor", "accounting"])
@pytest.mark.parametrize(
    "source",
    [
        "from fastapi import HTTPException",
        "from sqlalchemy import Session",
        "from pathlib import Path",
        "import csv",
        "import importlib",
        "from openscope.models import Scope",
        "from openscope import ActivityRecord",
        "from openscope.interfaces.library.registry import FactorRegistry",
        "from openscope.infrastructure.files.money import load_fx_csv",
        "from openscope.accounting.domain.models import ActivityRecord",
        "from .models import EmissionFactor",
        "open('input.csv')",
        "__import__('csv')",
    ],
)
def test_model_guard_rejects_external_or_reversed_dependencies(source: str, layer: Layer) -> None:
    with pytest.raises(AssertionError):
        _check_model_source(source, layer)


def test_only_accounting_can_depend_on_factor_value_models() -> None:
    source = "from openscope.factors.domain.models import FactorStatus"
    _check_model_source(source, "accounting")
    with pytest.raises(AssertionError):
        _check_model_source(source, "factor")


def test_production_consumers_no_longer_import_legacy_model_facades() -> None:
    spec = importlib.util.find_spec("openscope")
    assert spec is not None and spec.submodule_search_locations is not None
    root = Path(next(iter(spec.submodule_search_locations)))
    for path in root.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if not isinstance(node, ast.ImportFrom):
                continue
            assert node.module != "openscope.models", path
            if node.module == "openscope":
                assert not any(alias.name in _MODEL_NAMES for alias in node.names), path
