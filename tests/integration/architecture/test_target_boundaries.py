"""Target policy and shared readiness values are independent of presentation adapters."""

import ast
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

from tests.support.contracts.compatibility import REMOVED, assert_deleted_module


@pytest.mark.parametrize(
    "module",
    [
        "openscope.shared.validation",
        "openscope.planning.domain.target_models",
        "openscope.planning.domain.targets",
    ],
)
def test_target_domain_imports_without_disclosure_serializers_or_frameworks(module: str) -> None:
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
            "assert not any(name in sys.modules for name in ['openscope.disclosure',"
            "'openscope.targets','fastapi','sqlalchemy',"
            "'openscope.infrastructure.serialization.planning_targets'])",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    "first", ["openscope.disclosure", "openscope.targets", "openscope.shared.validation"]
)
def test_legacy_issue_and_target_imports_resolve_to_one_type_in_each_order(first: str) -> None:
    if first in REMOVED:
        assert_deleted_module(first)
    else:
        code = f"""
import importlib,sys
importlib.import_module({first!r})
assert not any(n=='openscope.api' or n.startswith('openscope.api.') for n in sys.modules)
"""
        result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        assert result.returncode == 0, result.stderr


def test_target_legacy_names_are_exact_aliases_and_old_exports_are_preserved() -> None:
    assert_deleted_module("openscope.targets")
    assert_deleted_module("openscope.disclosure")
    from openscope.planning.domain.target_models import TargetDisclosure
    from openscope.shared.validation import Check, Level

    assert TargetDisclosure.__module__ == "openscope.planning.domain.target_models"
    assert Check.__module__ == Level.__module__ == "openscope.shared.validation"


def test_runtime_composition_uses_canonical_policy_and_renderer_not_target_facade() -> None:
    spec = importlib.util.find_spec("openscope")
    assert spec is not None and spec.submodule_search_locations is not None
    root = Path(next(iter(spec.submodule_search_locations)))
    for relative in [
        "bootstrap.py",
        "interfaces/api/workspace/reporting.py",
        "interfaces/cli/planning.py",
    ]:
        tree = ast.parse((root / relative).read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                assert node.module != "openscope.targets"
                if node.module == "openscope":
                    assert all(alias.name != "targets" for alias in node.names)
