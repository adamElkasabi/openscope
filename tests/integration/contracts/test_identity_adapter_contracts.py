"""Pre-9c concrete format and SMTP/outbox effects, frozen before production edits."""

import gzip
import json
from pathlib import Path
from typing import Any

import pytest

from openscope.infrastructure.security import passwords as auth__passwords
from tests.support.contracts.compatibility import historical_pickle_boundary
from tests.support.contracts.identity_adapters import crypto_probe, mail_probe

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
        historical_pickle_boundary(encoded, expected=getattr(auth__passwords, name))
