"""Genuine accepted-12a configuration/security/body/rate/auth and assembled-stack contracts."""

import base64
import gzip
import inspect
import json
import pickle
from pathlib import Path
from typing import Any

import pytest
from support_middleware_contracts import probe

from openscope.api import auth, protection, settings, supplier_evidence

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
    module, attribute = name.split(".")
    model = getattr(
        {
            "auth": auth,
            "settings": settings,
            "protection": protection,
            "supplier_evidence": supplier_evidence,
        }[module],
        attribute,
    )
    contract = _BASELINE["metadata"][name]
    assert str(inspect.signature(model)) == contract["signature"]
    assert pickle.loads(base64.b64decode(contract["pickle"])) is model
