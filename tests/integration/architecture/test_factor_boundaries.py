"""Guard real factor-policy and calculator-port seams without speculative layers."""

import ast
import importlib.util
from pathlib import Path

import pytest

_ALLOWED = {
    "__future__",
    "collections.abc",
    "re",
    "typing",
    "openscope.factors.domain.edition",
    "openscope.factors.domain.models",
    "openscope.shared.errors",
    "openscope.shared.reporting",
}


def _check_policy(source: str) -> None:
    for node in ast.walk(ast.parse(source)):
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


def test_factor_policy_and_consumer_port_do_not_depend_on_io() -> None:
    for module in [
        "openscope.factors.domain.registry",
        "openscope.factors.domain.edition",
        "openscope.accounting.domain.ports",
    ]:
        spec = importlib.util.find_spec(module)
        assert spec is not None and spec.origin is not None
        _check_policy(Path(spec.origin).read_text())


@pytest.mark.parametrize(
    "source",
    [
        "import csv",
        "from pathlib import Path",
        "from importlib import resources",
        "from fastapi import HTTPException",
        "from sqlalchemy import Session",
        "from openscope.infrastructure.files.factors import load_factor_csv",
        "from openscope.factors import FactorRegistry",
        "from openscope.interfaces.library.registry import FactorRegistry",
        "from openscope.interfaces.library.calculator import Calculator",
        "open('factors.csv')",
        "__import__('csv')",
    ],
)
def test_factor_policy_guard_rejects_adapters_frameworks_and_facades(source: str) -> None:
    with pytest.raises(AssertionError):
        _check_policy(source)


def test_each_migrated_domain_file_has_an_explicit_boundary_guard() -> None:
    expected = {
        "openscope.factors.domain": {"__init__.py", "models.py", "registry.py", "edition.py"},
        "openscope.accounting.domain": {
            "__init__.py",
            "models.py",
            "ports.py",
            "quality.py",
            "calculator.py",
            "inventory.py",
            "energy.py",
            "evidence.py",
        },
    }
    for module, names in expected.items():
        spec = importlib.util.find_spec(module)
        assert spec is not None and spec.submodule_search_locations is not None
        actual = {
            str(path.relative_to(location))
            for location in spec.submodule_search_locations
            for path in Path(location).rglob("*.py")
        }
        assert actual == names, "Extend the model/policy guards deliberately when adding a surface"
