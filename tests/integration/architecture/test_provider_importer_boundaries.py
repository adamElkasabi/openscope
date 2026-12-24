"""Canonical provider ownership and actual source/import/pickle deletion with negative guards."""

from __future__ import annotations

import ast
import base64
import dataclasses
import gzip
import importlib
import importlib.util
import inspect
import json
import pickle
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

PROVIDERS = ("aib", "desnz", "eea", "useeio")
PREFIX = "openscope.infrastructure.files.factor_importers."


def check_owner(source: str) -> None:
    for n in ast.walk(ast.parse(source)):
        if isinstance(n, ast.ImportFrom):
            module = n.module or ""
            assert not module.startswith(
                (
                    "openscope.api",
                    "openscope.interfaces",
                    "openscope.interfaces.cli.main",
                    "openscope.importers",
                    "openscope.infrastructure.datasets",
                    "sqlalchemy",
                    "fastapi",
                    "starlette",
                )
            )
            assert module != "openscope"
            assert module != "openscope.infrastructure.system.settings"
        if isinstance(n, ast.Import):
            assert not any(
                a.name.startswith(
                    (
                        "openscope.api",
                        "openscope.importers",
                        "requests",
                        "httpx",
                        "urllib",
                        "sqlalchemy",
                    )
                )
                for a in n.names
            )
        if isinstance(n, ast.Call):
            name = ast.unparse(n.func)
            assert name not in {"eval", "exec", "__import__", "importlib.import_module"}
            assert name.split(".")[-1] not in {
                "getenv",
                "commit",
                "execute",
                "urlopen",
                "load_bundled_factors",
                "load_factor_dataset",
            }


@pytest.mark.parametrize("provider", PROVIDERS)
def test_provider_owner_is_cold_without_old_api_provider_io_or_optional_workbook_import(
    provider: str,
) -> None:
    name = PREFIX + provider
    module = importlib.import_module(name)
    assert module.__file__ is not None
    check_owner(Path(module.__file__).read_text())
    code = f"""
import importlib,sys
from pathlib import Path
from unittest.mock import patch
def guard(original):
    def wrapped(path,*args,**kwargs):
        if any(p.endswith(('.dist-info','.egg-info')) for p in path.parts):
            return original(path,*args,**kwargs)
        raise AssertionError('import-time application data read: '+str(path))
    return wrapped
with (
    patch.object(Path,'open',guard(Path.open)),
    patch.object(Path,'read_text',guard(Path.read_text)),
    patch.object(Path,'read_bytes',guard(Path.read_bytes)),
):
    importlib.import_module({name!r})
assert not any(n=='openscope.api' or n.startswith('openscope.api.') for n in sys.modules)
for forbidden in ['openscope.importers','openscope.interfaces.cli.main',
                  'openpyxl','fastapi','sqlalchemy','httpx']:
    assert forbidden not in sys.modules
"""
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    "source",
    [
        "from openscope.importers import aib",
        "from openscope.api import service",
        "from openscope.interfaces.api.app import create_app",
        "from openscope import Calculator",
        "from openscope.infrastructure.system.settings import Settings",
        "import httpx",
        "import requests",
        "from sqlalchemy import select",
        "session.commit()",
        "__import__('openscope.importers')",
        "from openscope.infrastructure.datasets.factors import load_bundled_factors",
        "load_factor_dataset('desnz-2025')",
    ],
)
def test_provider_guard_rejects_old_paths_http_sql_network_and_dataset_feedback(
    source: str,
) -> None:
    with pytest.raises(AssertionError):
        check_owner(source)


@pytest.mark.parametrize("suffix", ["", ".aib", ".desnz", ".eea", ".useeio"])
def test_old_provider_module_is_absent_in_source_and_cannot_import(suffix: str) -> None:
    import openscope

    assert openscope.__file__ is not None
    root = Path(openscope.__file__).parent
    assert not (root / "importers").exists()
    name = "openscope.importers" + suffix
    if suffix:
        with pytest.raises(ModuleNotFoundError):
            importlib.util.find_spec(name)
    else:
        assert importlib.util.find_spec(name) is None
    with pytest.raises(ModuleNotFoundError) as error:
        importlib.import_module(name)
    assert error.value.name == "openscope.importers"
    assert "importers" not in vars(openscope)


@pytest.mark.parametrize("provider", PROVIDERS)
def test_historical_provider_pickles_fail_deliberately_and_native_report_functions_round_trip(
    provider: str,
) -> None:
    fixture = (
        Path(__file__).parents[2]
        / "integration/contracts/fixtures/provider-importers-before.json.gz"
    )
    before = json.loads(gzip.decompress(fixture.read_bytes()))
    native = importlib.import_module(PREFIX + provider)
    for name, data in before["historical_pickles"][provider].items():
        with pytest.raises(ModuleNotFoundError) as error:
            pickle.loads(base64.b64decode(data))
        assert error.value.name == "openscope.importers"
        if name == "empty_report":
            report = native.ImportReport(factors=[])
            restored = pickle.loads(pickle.dumps(report, protocol=4))
            assert type(restored) is native.ImportReport and restored == report
        else:
            obj = getattr(native, name)
            assert obj.__module__ == PREFIX + provider
            assert pickle.loads(pickle.dumps(obj, protocol=4)) is obj


@pytest.mark.parametrize("provider", PROVIDERS)
def test_report_mutable_defaults_are_independent_and_instances_remain_mutable(
    provider: str,
) -> None:
    report_type = importlib.import_module(PREFIX + provider).ImportReport
    first, second = report_type(factors=[]), report_type(factors=[])
    assert first.factors is not second.factors
    for field in dataclasses.fields(first):
        value = getattr(first, field.name)
        if isinstance(value, (list, dict, set)):
            assert value is not getattr(second, field.name)
    first.factors = ["synthetic sentinel"]
    assert second.factors == []


def test_entire_production_tree_uses_native_importers_and_cli_resolves_each_consumed_owner() -> (
    None
):
    import openscope
    from openscope.interfaces.cli import main as cli

    assert openscope.__file__ is not None
    for p in Path(openscope.__file__).parent.rglob("*.py"):
        for n in ast.walk(ast.parse(p.read_text())):
            if isinstance(n, ast.ImportFrom):
                assert not (n.module or "").startswith("openscope.importers"), str(p)
                if n.module == "openscope":
                    assert "importers" not in {a.name for a in n.names}, str(p)
            if isinstance(n, ast.Import):
                assert not any(a.name.startswith("openscope.importers") for a in n.names), str(p)
    for provider in PROVIDERS:
        function: Any = getattr(cli, "cmd_import_" + provider)
        tree = ast.parse(inspect.getsource(function))
        imports = [n for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
        assert len(imports) == 1
        assert imports[0].module == "openscope.infrastructure.files.factor_importers"
        assert [a.name for a in imports[0].names] == [provider]
