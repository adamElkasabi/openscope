"""Target policy and shared readiness values are independent of presentation adapters."""

import ast
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest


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
    spec = importlib.util.find_spec("openscope")
    assert spec is not None and spec.submodule_search_locations is not None
    source = Path(next(iter(spec.submodule_search_locations))).parent
    script = (
        f"import sys,importlib;sys.path.insert(0,{str(source)!r});"
        f"importlib.import_module({first!r});"
        "from openscope import disclosure,targets;"
        "from openscope.shared.validation import Check,Level;"
        "from openscope.planning.domain.target_models import TargetDisclosure;"
        "assert disclosure.Check is targets.Check is Check;"
        "assert disclosure.Level is targets.Level is Level;"
        "assert targets.TargetDisclosure is TargetDisclosure"
    )
    result = subprocess.run([sys.executable, "-I", "-c", script], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_target_legacy_names_are_exact_aliases_and_old_exports_are_preserved() -> None:
    from openscope import disclosure, targets
    from openscope.infrastructure.serialization import planning_targets as renderers
    from openscope.planning.domain import target_models
    from openscope.planning.domain import targets as policies
    from openscope.shared.validation import Check, Level

    assert targets.__all__ == ["TargetDisclosure", "build", "to_csv", "to_json", "to_markdown"]
    assert targets.build is policies.build
    for name in ["Milestone", "Target", "LeverContribution", "TargetDisclosure"]:
        assert getattr(targets, name) is getattr(target_models, name)
    for name in ["to_csv", "to_json", "to_markdown", "_t", "_share"]:
        assert getattr(targets, name) is getattr(renderers, name)
    assert disclosure.Check is targets.Check is Check
    assert disclosure.Level is targets.Level is Level
    assert Check.__module__ == Level.__module__ == "openscope.shared.validation"
    assert targets.TargetDisclosure.__module__ == "openscope.planning.domain.target_models"
    tree = ast.parse(Path(targets.__file__).read_text())
    assert not any(isinstance(node, (ast.ClassDef, ast.FunctionDef)) for node in ast.walk(tree))


def test_runtime_composition_uses_canonical_policy_and_renderer_not_target_facade() -> None:
    spec = importlib.util.find_spec("openscope")
    assert spec is not None and spec.submodule_search_locations is not None
    root = Path(next(iter(spec.submodule_search_locations)))
    for relative in ["api/app.py", "api/service.py", "cli.py"]:
        tree = ast.parse((root / relative).read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                assert node.module != "openscope.targets"
                if node.module == "openscope":
                    assert all(alias.name != "targets" for alias in node.names)
