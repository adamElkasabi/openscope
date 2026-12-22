"""Actual root I/O deletion, canonical consumption and no new adapter policy/feedback."""

from __future__ import annotations

import ast
import base64
import gzip
import importlib
import importlib.util
import json
import pickle
import subprocess
import sys
from pathlib import Path

import pytest

OWNERS = (
    "openscope.infrastructure.files.activities",
    "openscope.infrastructure.files.results",
    "openscope.infrastructure.serialization.json_output",
)


def check_owner(source: str, *, serialization: bool) -> None:
    for n in ast.walk(ast.parse(source)):
        if isinstance(n, ast.ImportFrom):
            module = n.module or ""
            assert not module.startswith(
                (
                    "openscope.api",
                    "openscope.interfaces",
                    "openscope.interfaces.cli.main",
                    "openscope.io",
                )
            )
            assert not module.startswith(("sqlalchemy", "fastapi", "starlette"))
            assert module != "openscope"  # No transitive facade dependency for an explicit adapter.
            assert not (serialization and module in {"pathlib", "csv"})
        if isinstance(n, ast.Import):
            assert not any(
                a.name.startswith(
                    (
                        "openscope.api",
                        "openscope.interfaces",
                        "openscope.interfaces.cli.main",
                        "openscope.io",
                        "requests",
                        "httpx",
                        "sqlalchemy",
                    )
                )
                for a in n.names
            )
        if isinstance(n, ast.Call):
            name = ast.unparse(n.func)
            assert name not in {"eval", "exec", "__import__", "importlib.import_module"}
            assert name.split(".")[-1] not in {"getenv", "commit", "flush", "execute", "urlopen"}
            if serialization:
                assert name.split(".")[-1] not in {
                    "open",
                    "read_bytes",
                    "read_text",
                    "write_bytes",
                    "write_text",
                }


@pytest.mark.parametrize("name", OWNERS)
def test_native_owner_has_no_legacy_http_sql_or_import_time_file_io(name: str) -> None:
    module = importlib.import_module(name)
    assert module.__file__ is not None
    check_owner(Path(module.__file__).read_text(), serialization=".serialization." in name)
    code = f"""
import importlib,sys
from pathlib import Path
from unittest.mock import patch
# Pydantic legitimately discovers installed plugin metadata; this is not application data.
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
for forbidden in [
    'openscope.io','openscope.interfaces.cli.main','fastapi','starlette','sqlalchemy',
    'httpx','anthropic','cryptography',
]:
    assert forbidden not in sys.modules
"""
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    "serialization,source",
    [
        (False, "from openscope.io import read_activities"),
        (False, "from openscope.api import service"),
        (False, "from openscope.interfaces.api.app import create_app"),
        (False, "from openscope import Calculator"),
        (False, "import httpx"),
        (False, "from sqlalchemy import select"),
        (False, "session.commit()"),
        (False, "__import__('openscope.io')"),
        (True, "from pathlib import Path"),
        (True, "path.open()"),
        (True, "path.write_text('x')"),
    ],
)
def test_owner_guards_reject_hidden_legacy_io_and_outward_dependencies(
    serialization: bool, source: str
) -> None:
    with pytest.raises(AssertionError):
        check_owner(source, serialization=serialization)


def test_old_io_module_is_absent_and_import_cannot_fall_back_to_a_shim() -> None:
    import openscope

    assert openscope.__file__ is not None
    assert not (Path(openscope.__file__).parent / "io.py").exists()
    assert not (Path(openscope.__file__).parent / "io").exists()
    assert importlib.util.find_spec("openscope.io") is None
    with pytest.raises(ModuleNotFoundError) as error:
        importlib.import_module("openscope.io")
    assert error.value.name == "openscope.io"
    assert "io" not in vars(openscope)


def test_every_production_consumer_uses_canonical_owners_not_deleted_imports() -> None:
    import openscope
    from openscope.infrastructure.files import activities, results
    from openscope.infrastructure.serialization import json_output
    from openscope.interfaces.api.workspace import inventories as service__composition
    from openscope.interfaces.cli import inventory as cli

    assert vars(service__composition)["read_activities"] is activities.read_activities
    assert vars(cli)["read_activities"] is activities.read_activities
    assert vars(cli)["write_results"] is results.write_results
    assert vars(cli)["dumps_json"] is json_output.dumps_json
    assert openscope.__file__ is not None
    for p in Path(openscope.__file__).parent.rglob("*.py"):
        for n in ast.walk(ast.parse(p.read_text())):
            if isinstance(n, ast.ImportFrom):
                assert n.module != "openscope.io", str(p)
                if n.module == "openscope":
                    assert "io" not in {a.name for a in n.names}, str(p)
            if isinstance(n, ast.Import):
                assert "openscope.io" not in {a.name for a in n.names}, str(p)


@pytest.mark.parametrize("name", ["read_activities", "write_results", "dumps_json"])
def test_recorded_old_function_pickles_fail_deliberately_but_native_functions_round_trip(
    name: str,
) -> None:
    fixture = Path(__file__).parents[2] / "integration/contracts/fixtures/io-closure-before.json.gz"
    before = json.loads(gzip.decompress(fixture.read_bytes()))
    with pytest.raises(ModuleNotFoundError) as error:
        pickle.loads(base64.b64decode(before["old_function_pickles"][name]))
    assert error.value.name == "openscope.io"
    owners = {"read_activities": OWNERS[0], "write_results": OWNERS[1], "dumps_json": OWNERS[2]}
    function = getattr(importlib.import_module(owners[name]), name)
    assert function.__module__ == owners[name]
    assert pickle.loads(pickle.dumps(function, protocol=4)) is function
