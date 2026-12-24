"""Genuine accepted-12a configuration/security/body/rate/auth and assembled-stack contracts."""

import gzip
import inspect
import json
from pathlib import Path
from typing import Any

import pytest

from tests.support.contracts.compatibility import historical_pickle_boundary
from tests.support.contracts.middleware_contracts import probe

_BASELINE: dict[str, Any] = json.loads(
    gzip.decompress(
        (Path(__file__).parent / "fixtures/configuration-middleware-before.json.gz").read_bytes()
    )
)


@pytest.mark.parametrize("case", _BASELINE["cases"], ids=lambda c: str(c["kind"] + ":" + c["name"]))
def test_original_configuration_middleware_behavior(case: dict[str, Any]) -> None:
    assert probe(case) == case["expected"]


@pytest.mark.parametrize("name", _BASELINE["metadata"])
def test_original_constructor_signature_and_historical_class_pickle(name: str) -> None:
    from tests.support.contracts.compatibility import assert_deleted_module, native_export

    module, attribute = name.split(".")
    model = native_export("openscope.api." + module, attribute)
    historical_pickle_boundary(_BASELINE["metadata"][name]["pickle"], expected=model)
    assert_deleted_module("openscope.api." + module)
    parameters = inspect.signature(model).parameters
    if module == "auth":
        assert tuple(parameters) == ("app", "settings", "bindings")
    elif module == "supplier_evidence":
        assert tuple(parameters) == ("app", "file_limit")
    else:
        assert str(inspect.signature(model)) == _BASELINE["metadata"][name]["signature"]
