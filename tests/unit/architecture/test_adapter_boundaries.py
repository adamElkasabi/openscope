"""Provider/ledger placement, lazy public exports and SDK-free application imports."""

import ast
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize(
    "module",
    [
        "openscope.infrastructure.ai.anthropic",
        "openscope.infrastructure.files.classification_ledger",
        "openscope.classify.llm",
        "openscope.classify.ledger",
    ],
)
def test_provider_and_ledger_can_be_imported_first(module: str) -> None:
    spec = importlib.util.find_spec("openscope")
    assert spec is not None and spec.submodule_search_locations is not None
    source = Path(next(iter(spec.submodule_search_locations))).parent
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            f"import sys,importlib;sys.path.insert(0,{str(source)!r});"
            f"importlib.import_module({module!r})",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_cold_application_import_does_not_load_provider_adapter_or_sdk() -> None:
    spec = importlib.util.find_spec("openscope")
    assert spec is not None and spec.submodule_search_locations is not None
    source = Path(next(iter(spec.submodule_search_locations))).parent
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            f"import sys;sys.path.insert(0,{str(source)!r});"
            "import openscope.classify.application.classify_ledger;"
            "assert 'openscope.infrastructure.ai.anthropic' not in sys.modules;"
            "assert 'anthropic' not in sys.modules;"
            "assert 'openscope.infrastructure.files.classification_ledger' not in sys.modules",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_legacy_provider_and_ledger_modules_are_only_exact_exports() -> None:
    for name in ["llm", "ledger"]:
        spec = importlib.util.find_spec(f"openscope.classify.{name}")
        assert spec is not None and spec.origin is not None
        tree = ast.parse(Path(spec.origin).read_text())
        assert not any(isinstance(node, (ast.ClassDef, ast.FunctionDef)) for node in tree.body)


def test_api_cli_consume_canonical_provider_and_ledger_paths() -> None:
    spec = importlib.util.find_spec("openscope")
    assert spec is not None and spec.submodule_search_locations is not None
    root = Path(next(iter(spec.submodule_search_locations)))
    for path in [root / "api/service.py", root / "cli.py"]:
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.ImportFrom):
                assert node.module not in {"openscope.classify.llm", "openscope.classify.ledger"}
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                assert not (node.value.id == "cl" and node.attr in {"LLMClassifier", "read_ledger"})
