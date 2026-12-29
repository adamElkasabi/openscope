"""Step 13 actual deletion, inward cold imports and explicit final composition contracts."""

from __future__ import annotations

import ast
import pickle
import subprocess
import sys
from pathlib import Path

import pytest

from tests.support.contracts.compatibility import REMOVED, assert_deleted_module


def check_imports(source: str) -> None:
    """Reject all removed paths, including from-parent and constant dynamic imports."""
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom):
            modules = [node.module or "", *[(node.module or "") + "." + a.name for a in node.names]]
        elif isinstance(node, ast.Import):
            modules = [a.name for a in node.names]
        elif isinstance(node, ast.Call) and ast.unparse(node.func) in {
            "importlib.import_module",
            "__import__",
        }:
            modules = (
                [node.args[0].value]
                if node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)
                else []
            )
        else:
            modules = []
        for module in modules:
            assert not any(module == old or module.startswith(old + ".") for old in REMOVED)


@pytest.mark.parametrize("module", REMOVED)
def test_required_old_module_absent_from_source_and_imports(module: str) -> None:
    import openscope

    assert openscope.__file__ is not None
    root = Path(openscope.__file__).parent.parent
    path = root / module.replace(".", "/")
    assert not path.with_suffix(".py").exists()
    assert not path.exists()
    assert_deleted_module(module)


@pytest.mark.parametrize(
    "source",
    [
        "from openscope import engine",
        "from openscope.api import db",
        "import openscope.api.auth",
        "from openscope.classify import rules",
        "from openscope.factors.registry import FactorRegistry",
        'importlib.import_module("openscope.api.service")',
        '__import__("openscope.money")',
    ],
)
def test_deleted_import_guard_has_negative_controls(source: str) -> None:
    with pytest.raises(AssertionError):
        check_imports(source)


def test_whole_production_tree_has_no_deleted_import_or_fake_module_registration() -> None:
    import openscope

    assert openscope.__file__ is not None
    for path in Path(openscope.__file__).parent.rglob("*.py"):
        source = path.read_text()
        check_imports(source)
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for target in targets:
                    assert not isinstance(target, ast.Attribute) or target.attr not in {
                        "__module__",
                        "__qualname__",
                    }
                    assert (
                        not isinstance(target, ast.Subscript)
                        or ast.unparse(target.value) != "sys.modules"
                    )


@pytest.mark.parametrize(
    "module",
    [
        "openscope",
        "openscope.accounting.domain.calculator",
        "openscope.accounting.domain.inventory",
        "openscope.classify",
        "openscope.classify.application.classify_ledger",
        "openscope.factors",
        "openscope.factors.domain.registry",
        "openscope.planning.domain.pathways",
        "openscope.reporting.domain.models",
        "openscope.identity.application.sessions",
        "openscope.suppliers.application.incorporation",
        "openscope.workspace.application.inventories",
    ],
)
def test_inward_modules_no_longer_have_root_transitive_dataset_feedback(module: str) -> None:
    code = f"""import importlib,sys
importlib.import_module({module!r})
for n in sys.modules:
    assert not n.startswith(('openscope.infrastructure','openscope.interfaces',
                             'openscope.composition','openscope.api'))
assert not any(n in sys.modules for n in ['fastapi','sqlalchemy','openpyxl','anthropic','arelle'])
"""
    result = subprocess.run([sys.executable, "-c", code], text=True, capture_output=True)
    assert result.returncode == 0, result.stderr


def test_workspace_is_feature_composition_not_a_renamed_service_or_dynamic_wrapper() -> None:
    from openscope.infrastructure.system.settings import Settings
    from openscope.interfaces.api.workspace.composition import Workspace, create_workspace

    workspace = create_workspace(Settings(datasets=[]))
    assert set(vars(workspace)) == {
        "catalog",
        "inventories",
        "classification",
        "reporting",
        "demo",
        "assurance",
        "consolidation",
        "retention",
    }
    assert not any(
        name in vars(Workspace)
        for name in ["create_inventory", "create_run", "disclosure", "__getattr__"]
    )
    assert workspace.inventories.catalog is workspace.classification.catalog is workspace.catalog
    assert (
        workspace.classification.inventories
        is workspace.reporting.inventories
        is workspace.demo.inventories
        is workspace.inventories
    )
    assert (
        workspace.inventories.retention is workspace.classification.retention is workspace.retention
    )
    assert len(workspace.catalog.registry) == 17
    assert workspace.catalog.meta().version == "0.15.0"


def test_only_intentional_public_facade_and_native_object_roundtrips_remain() -> None:
    import openscope
    import openscope.classify as classification
    from openscope.accounting.domain.calculator import Calculator as PureCalculator
    from openscope.infrastructure.security.passwords import password_hash
    from openscope.interfaces.library.calculator import Calculator
    from openscope.interfaces.library.registry import FactorRegistry
    from openscope.pcaf import Exposure, Portfolio
    from openscope.pcaf.schemas import v1

    assert openscope.Calculator is Calculator
    assert openscope.FactorRegistry is FactorRegistry
    assert Calculator.calculate is PureCalculator.calculate
    calculator = Calculator()
    assert isinstance(calculator.registry, FactorRegistry)
    assert len(calculator.registry) == 17
    assert Exposure is v1.Exposure and Portfolio is v1.Portfolio
    for obj in [
        Calculator,
        FactorRegistry,
        classification.RuleSet,
        classification.SupplierMemory,
        password_hash,
    ]:
        assert pickle.loads(pickle.dumps(obj)) is obj
        assert obj.__module__ not in REMOVED
    for obj in [
        Calculator(),
        FactorRegistry.bundled(),
        classification.RuleSet.default(),
        classification.SupplierMemory(),
    ]:
        assert type(pickle.loads(pickle.dumps(obj))) is type(obj)
    assert "openscope.classify.models" not in sys.modules


def test_reverse_legacy_error_and_constructor_bridges_are_not_retained() -> None:
    import inspect

    from openscope.interfaces.api import error_mapping
    from openscope.interfaces.api.middleware.authentication import AuthMiddleware
    from openscope.interfaces.api.middleware.evidence import EvidenceBodyLimit

    assert not hasattr(error_mapping, "identity_errors_from_security")
    assert not hasattr(error_mapping, "supplier_errors_from_legacy")
    assert tuple(inspect.signature(AuthMiddleware).parameters) == ("app", "settings", "bindings")
    assert tuple(inspect.signature(EvidenceBodyLimit).parameters) == ("app", "file_limit")
