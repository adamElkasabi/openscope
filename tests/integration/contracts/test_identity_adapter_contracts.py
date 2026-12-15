"""Pre-9c concrete format and SMTP/outbox effects, frozen before production edits."""

import base64
import gzip
import json
import pickle
from pathlib import Path
from typing import Any

import pytest
from support_identity_adapters import crypto_probe, mail_probe

from openscope.api import auth

_BASELINE: dict[str, Any] = json.loads(
    gzip.decompress(
        (Path(__file__).parent / "fixtures/identity-adapters-before.json.gz").read_bytes()
    )
)


@pytest.mark.parametrize("case", _BASELINE["crypto"])
def test_pre_extraction_encryption_format_and_errors(case: dict[str, Any]) -> None:
    assert crypto_probe(case) == case["expected"]


@pytest.mark.parametrize("case", _BASELINE["mail"], ids=lambda case: str(case["name"]))
def test_pre_extraction_smtp_order_and_outbox_effects(case: dict[str, Any]) -> None:
    assert mail_probe(case) == case["expected"]


def test_pre_extraction_password_function_pickle_imports() -> None:
    for name, encoded in _BASELINE["pickles"].items():
        assert pickle.loads(base64.b64decode(encoded)) is getattr(auth, name)
