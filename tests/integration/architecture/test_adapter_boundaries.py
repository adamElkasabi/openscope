"""Provider/ledger placement, lazy public exports and SDK-free application imports."""

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

from tests.support.contracts.compatibility import REMOVED, assert_deleted_module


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
    if module in REMOVED:
        assert_deleted_module(module)
    else:
        code = f"""
import importlib,sys
importlib.import_module({module!r})
assert not any(n=='openscope.api' or n.startswith('openscope.api.') for n in sys.modules)
"""
        result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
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
    assert_deleted_module("openscope.classify.llm")
    assert_deleted_module("openscope.classify.ledger")
    from openscope.infrastructure.ai.anthropic import LLMClassifier
    from openscope.infrastructure.files.classification_ledger import read_ledger

    assert LLMClassifier.__module__ == "openscope.infrastructure.ai.anthropic"
    assert read_ledger.__module__ == "openscope.infrastructure.files.classification_ledger"


def test_api_cli_consume_canonical_provider_and_ledger_paths() -> None:
    from openscope.infrastructure.ai.anthropic import LLMClassifier
    from openscope.infrastructure.files.classification_ledger import read_ledger
    from openscope.interfaces.api.workspace import classification
    from openscope.interfaces.cli import classification as commands

    assert vars(classification)["LLMClassifier"] is vars(commands)["LLMClassifier"] is LLMClassifier
    assert vars(classification)["read_ledger"] is vars(commands)["read_ledger"] is read_ledger
