"""Static import guards for migrated pure shared modules, with rejection tests.

This deliberately small allowed-import surface rejects framework, filesystem and
loader dependencies. It is a source guard, not a general proof against arbitrary
Python side effects. Public behavior also has independent numerical regressions.
"""

import ast
import importlib.util
from pathlib import Path

import pytest

_PURE_STDLIB = frozenset(
    {
        "__future__",
        "collections",
        "dataclasses",
        "datetime",
        "decimal",
        "enum",
        "fractions",
        "functools",
        "itertools",
        "math",
        "numbers",
        "operator",
        "re",
        "statistics",
        "typing",
    }
)


def _check_source(source: str, filename: str) -> None:
    tree = ast.parse(source, filename=filename)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            assert not node.level, f"Use explicit kernel imports: {filename}:{node.lineno}"
            modules = [node.module or ""]
        else:
            continue
        for module in modules:
            assert (
                module.startswith("openscope.shared.")
                or module == "openscope.shared"
                or module.split(".")[0] in _PURE_STDLIB
            ), (filename, module)
    assert not any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in {"open", "__import__", "eval", "exec"}
        for node in ast.walk(tree)
    ), f"No filesystem/dynamic-loader escape hatch in kernel: {filename}"


def test_shared_kernel_imports_only_standard_library_or_itself() -> None:
    spec = importlib.util.find_spec("openscope.shared")
    assert spec is not None and spec.submodule_search_locations is not None
    root = Path(next(iter(spec.submodule_search_locations)))
    for path in root.rglob("*.py"):
        _check_source(path.read_text(), str(path))


@pytest.mark.parametrize(
    "source",
    [
        "import fastapi",
        "from sqlalchemy import Session",
        "from pathlib import Path",
        "import csv",
        "import os",
        "import io",
        "import importlib",
        "from openscope.infrastructure.files.money import load_fx_csv",
        "from openscope.api import app",
        "from openscope.interfaces.library.money import FXTable",
        "from .. import money",
        "open('rates.csv')",
        "__import__('csv')",
        "eval('1')",
        "exec('pass')",
    ],
)
def test_boundary_guard_rejects_external_io_and_dynamic_loaders(source: str) -> None:
    with pytest.raises(AssertionError):
        _check_source(source, "forbidden.py")
