"""Report values/metrics are canonical, pure, and independent of legacy orchestration."""

import ast
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

from openscope.accounting.domain.inventory import Inventory
from openscope.reporting.domain.models import Disclosure, Framework, Period, Row
from openscope.shared.validation import Check, Level

_ALLOWED = {
    "__future__",
    "dataclasses",
    "enum",
    "collections",
    "collections.abc",
    "re",
    "typing",
    "math",
    "decimal",
    "urllib.parse",
    "openscope.reporting.domain.xbrl_catalog",
    "openscope.accounting.domain.models",
    "openscope.reporting.domain.models",
    "openscope.reporting.domain.metrics",
    "openscope.accounting.domain.inventory",
    "openscope.accounting.domain.energy",
    "openscope.shared.reporting",
    "openscope.shared.validation",
}


def _check(source: str) -> None:
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom):
            assert not node.level and node.module in _ALLOWED
        elif isinstance(node, ast.Import):
            assert all(alias.name in _ALLOWED for alias in node.names)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id not in {"open", "__import__", "eval", "exec"}


def test_reporting_domain_is_bounded_pure_policy() -> None:
    spec = importlib.util.find_spec("openscope.reporting")
    assert spec is not None and spec.submodule_search_locations is not None
    root = Path(next(iter(spec.submodule_search_locations)))
    assert {str(p.relative_to(root)) for p in root.rglob("*.py")} == {
        "__init__.py",
        "domain/__init__.py",
        "domain/models.py",
        "domain/tables.py",
        "domain/metrics.py",
        "domain/readiness.py",
        "domain/basis.py",
        "domain/xbrl_catalog.py",
        "domain/xbrl_facts.py",
        "domain/xbrl_coverage.py",
        "application/__init__.py",
        "application/build_disclosure.py",
        "application/ports.py",
        "application/xbrl.py",
        "composition.py",
    }
    for path in (root / "domain").rglob("*.py"):
        _check(path.read_text())


@pytest.mark.parametrize(
    "source",
    [
        "from openscope.disclosure import Disclosure",
        "from openscope.xbrl import export",
        "from openscope.xbrl_catalog import Mapping",
        "from openscope.inventory import Inventory",
        "import json",
        "import csv",
        "import io",
        "from pathlib import Path",
        "from fastapi import HTTPException",
        "from sqlalchemy import Session",
        "from .models import Period",
        "open('report.csv')",
        "__import__('csv')",
        "eval('1')",
        "exec('pass')",
    ],
)
def test_reporting_guard_rejects_facades_adapters_and_io(source: str) -> None:
    with pytest.raises(AssertionError):
        _check(source)


@pytest.mark.parametrize(
    "module",
    [
        "openscope.reporting.domain.models",
        "openscope.reporting.domain.metrics",
        "openscope.reporting.domain.readiness",
        "openscope.reporting.domain.basis",
        "openscope.reporting.domain.xbrl_catalog",
        "openscope.reporting.domain.xbrl_facts",
        "openscope.reporting.domain.xbrl_coverage",
        "openscope.reporting.domain.tables",
    ],
)
def test_cold_domain_import_does_not_load_disclosure_xbrl_or_adapters(module: str) -> None:
    code = f"""
import importlib, sys
importlib.import_module({module!r})
assert not any(name in sys.modules for name in (
    'openscope.disclosure', 'openscope.xbrl', 'openscope.xbrl_catalog', 'fastapi', 'sqlalchemy',
    'openscope.api.service', 'openscope.cli', 'openscope.energy', 'openscope.inventory',
))
"""
    result = subprocess.run([sys.executable, "-c", code], text=True, capture_output=True)
    assert result.returncode == 0, result.stderr


def test_runtime_type_consumers_do_not_use_legacy_model_exports() -> None:
    spec = importlib.util.find_spec("openscope")
    assert spec is not None and spec.submodule_search_locations is not None
    root = Path(next(iter(spec.submodule_search_locations)))
    for path in root.rglob("*.py"):
        if path.name == "disclosure.py":
            continue
        tree = ast.parse(path.read_text())
        aliases: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module == "openscope.disclosure":
                assert not {a.name for a in node.names} & {
                    "Framework",
                    "Row",
                    "Period",
                    "Disclosure",
                    "_metrics",
                    "_value",
                }, path
            if isinstance(node, ast.ImportFrom) and node.module == "openscope":
                aliases.update(a.asname or a.name for a in node.names if a.name == "disclosure")
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Attribute)
                and isinstance(node.value, ast.Name)
                and node.value.id in aliases
            ):
                assert node.attr not in {"Framework", "Row", "Period", "Disclosure"}, path


def test_mutability_default_factories_and_live_readiness_projection() -> None:
    first, second = Period(Inventory([]), 2025), Period(Inventory([]), 2024)
    first.descriptions["scope1"] = "First period"
    assert second.descriptions == {}
    row = Row("scope1", "Scope 1", "ref", "tCO2e", 4, 2)
    report = Disclosure(Framework.ESRS, "Title", 2025, 2024, None, [row], [], [], None)
    assert report.ready
    row.current = 6
    assert report.as_dict()["rows"] == [
        {
            "key": "scope1",
            "label": "Scope 1",
            "reference": "ref",
            "unit": "tCO2e",
            "current": 6,
            "prior": 2,
            "base": None,
            "indent": 0,
            "note": "",
            "section": "E1-6",
            "change_vs_prior": 2.0,
            "change_vs_base": None,
        }
    ]
    report.checks.append(Check(Level.WARNING, "warning", "Warning"))
    assert report.ready
    report.checks.append(Check(Level.BLOCKER, "blocker", "Blocker"))
    assert not report.ready
    report.checks.pop()
    assert report.ready
    projected = report.as_dict()
    assert projected["basis"] is report.basis


def test_legacy_disclosure_no_longer_owns_readiness_or_basis_implementations() -> None:
    spec = importlib.util.find_spec("openscope.disclosure")
    assert spec is not None and spec.origin is not None
    tree = ast.parse(Path(spec.origin).read_text())
    assert not any(isinstance(node, ast.FunctionDef) for node in tree.body)
    assert not any(isinstance(node, ast.ClassDef) for node in tree.body)


def test_canonical_catalog_has_only_standard_library_dependencies() -> None:
    spec = importlib.util.find_spec("openscope.reporting.domain.xbrl_catalog")
    assert spec is not None and spec.origin is not None
    for node in ast.walk(ast.parse(Path(spec.origin).read_text())):
        if isinstance(node, ast.ImportFrom):
            assert not node.level and node.module in {"dataclasses", "typing"}
        elif isinstance(node, ast.Import):
            assert all(alias.name in {"dataclasses", "typing"} for alias in node.names)


def test_legacy_catalog_is_alias_only_without_wrappers_or_registry_copy() -> None:
    spec = importlib.util.find_spec("openscope.xbrl_catalog")
    assert spec is not None and spec.origin is not None
    for node in ast.parse(Path(spec.origin).read_text()).body:
        if isinstance(node, ast.Expr):
            assert isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)
        elif isinstance(node, ast.ImportFrom):
            assert node.module == "openscope.reporting.domain.xbrl_catalog"
        else:
            assert isinstance(node, ast.Assign)
            assert len(node.targets) == 1
            assert isinstance(node.targets[0], ast.Name) and node.targets[0].id == "__all__"
            assert isinstance(node.value, ast.List)


def test_production_and_verification_script_catalog_consumers_use_canonical_owner() -> None:
    spec = importlib.util.find_spec("openscope")
    assert spec is not None and spec.submodule_search_locations is not None
    root = Path(next(iter(spec.submodule_search_locations)))
    repository = Path(__file__).resolve().parents[3]
    for path in [*root.rglob("*.py"), *(repository / "scripts").rglob("*.py")]:
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.ImportFrom):
                assert node.module != "openscope.xbrl_catalog", path
                if node.module == "openscope":
                    assert all(a.name != "xbrl_catalog" for a in node.names), path
            elif isinstance(node, ast.Import):
                assert all(a.name != "openscope.xbrl_catalog" for a in node.names), path


def test_legacy_catalog_cold_import_does_not_load_exporter_or_adapters() -> None:
    code = """
import sys
from openscope import xbrl_catalog as legacy
from openscope.reporting.domain import xbrl_catalog as canonical
assert legacy.Mapping is canonical.Mapping
assert legacy.MAPPINGS is canonical.MAPPINGS
assert not any(name in sys.modules for name in (
    'openscope.disclosure', 'openscope.xbrl', 'openscope.api.extensions', 'fastapi', 'sqlalchemy',
))
"""
    result = subprocess.run([sys.executable, "-c", code], text=True, capture_output=True)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    "module",
    [
        "openscope.reporting.application.build_disclosure",
        "openscope.reporting.application.xbrl",
        "openscope.reporting.application.ports",
    ],
)
def test_application_imports_no_concrete_adapters_or_legacy_modules(module: str) -> None:
    spec = importlib.util.find_spec(module)
    assert spec is not None and spec.origin is not None
    for node in ast.walk(ast.parse(Path(spec.origin).read_text())):
        if isinstance(node, ast.ImportFrom):
            assert not node.level
            assert node.module is not None
            assert node.module in {
                "__future__",
                "math",
                "hashlib",
                "typing",
                "collections.abc",
            } or node.module.startswith(
                (
                    "openscope.reporting.domain.",
                    "openscope.reporting.application.",
                    "openscope.shared.",
                    "openscope.accounting.domain.",
                )
            )
        elif isinstance(node, ast.Import):
            assert all(alias.name in {"math", "hashlib"} for alias in node.names)
    code = f"""
import importlib, sys
importlib.import_module({module!r})
assert not any(name in sys.modules for name in (
    'openscope.disclosure', 'openscope.xbrl', 'openscope.xbrl_catalog', 'fastapi', 'sqlalchemy',
    'openscope.reporting.composition',
))
assert not any(name.startswith('openscope.infrastructure.serialization') for name in sys.modules)
"""
    result = subprocess.run([sys.executable, "-c", code], text=True, capture_output=True)
    assert result.returncode == 0, result.stderr


def test_export_ports_have_no_any_framework_or_serialization_types() -> None:
    spec = importlib.util.find_spec("openscope.reporting.application.ports")
    assert spec is not None and spec.origin is not None
    tree = ast.parse(Path(spec.origin).read_text())
    assert not any(
        isinstance(n, ast.Name) and n.id in {"Any", "Session", "Request", "Element", "Path"}
        for n in ast.walk(tree)
    )
    protocols = {n.name for n in tree.body if isinstance(n, ast.ClassDef)}
    assert protocols == {"InstanceWriter", "InstanceValidator", "EvidenceWriter"}


@pytest.mark.parametrize("module", ["openscope.disclosure", "openscope.xbrl"])
def test_remaining_legacy_reporting_roots_are_alias_only(module: str) -> None:
    spec = importlib.util.find_spec(module)
    assert spec is not None and spec.origin is not None
    for node in ast.parse(Path(spec.origin).read_text()).body:
        assert isinstance(node, ast.ImportFrom) or (
            isinstance(node, ast.Expr)
            and isinstance(node.value, ast.Constant)
            and isinstance(node.value.value, str)
        )


def test_phase_closed_production_and_script_consumers_do_not_use_reporting_shims() -> None:
    spec = importlib.util.find_spec("openscope")
    assert spec is not None and spec.submodule_search_locations is not None
    root = Path(next(iter(spec.submodule_search_locations)))
    repository = Path(__file__).resolve().parents[3]
    shims = {root / name for name in ["disclosure.py", "xbrl.py", "xbrl_catalog.py"]}
    for path in [*root.rglob("*.py"), *(repository / "scripts").rglob("*.py")]:
        if path in shims:
            continue
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.ImportFrom):
                assert node.module not in {
                    "openscope.disclosure",
                    "openscope.xbrl",
                    "openscope.xbrl_catalog",
                }, path
                if node.module == "openscope":
                    assert not {a.name for a in node.names} & {
                        "disclosure",
                        "xbrl",
                        "xbrl_catalog",
                    }, path
            elif isinstance(node, ast.Import):
                assert not {a.name for a in node.names} & {
                    "openscope.disclosure",
                    "openscope.xbrl",
                    "openscope.xbrl_catalog",
                }, path


def test_report_builder_coordinates_policy_without_owning_row_layout() -> None:
    spec = importlib.util.find_spec("openscope.reporting.application.build_disclosure")
    assert spec is not None and spec.origin is not None
    tree = ast.parse(Path(spec.origin).read_text())
    calls = {
        n.func.id
        for n in ast.walk(tree)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
    }
    assert {
        "inventory_metrics",
        "readiness_checks",
        "energy_checks",
        "basis_of_preparation",
        "build_table",
    } <= calls
    assert "Row" not in calls
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            assert not any(a.asname and a.asname.startswith("_") for a in node.names)
