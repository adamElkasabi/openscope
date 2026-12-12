"""Fresh-process canonical and legacy imports protect against facade cycles."""

import subprocess
import sys

import pytest


@pytest.mark.parametrize(
    "order",
    [
        (
            "openscope.shared.reporting",
            "openscope.factors.domain.models",
            "openscope.accounting.domain.models",
        ),
        (
            "openscope.accounting.domain.models",
            "openscope.models",
            "openscope.factors.domain.models",
        ),
        ("openscope.models", "openscope.factors.domain.models", "openscope.shared.reporting"),
    ],
)
def test_model_imports_in_fresh_process(order: tuple[str, ...]) -> None:
    code = f"""
import importlib
for name in {order!r}:
    importlib.import_module(name)
import openscope
from openscope import models
from openscope.accounting.domain.models import ActivityRecord, EmissionResult
from openscope.factors.domain.models import EmissionFactor, FactorStatus
from openscope.shared.reporting import Scope
assert openscope.ActivityRecord is models.ActivityRecord is ActivityRecord
assert models.EmissionResult is EmissionResult
assert openscope.EmissionFactor is models.EmissionFactor is EmissionFactor
assert models.FactorStatus is FactorStatus
assert openscope.Scope is models.Scope is Scope
print('FRESH_IMPORTS_PASSED')
"""
    result = subprocess.run(
        [sys.executable, "-I", "-c", code],
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.strip() == "FRESH_IMPORTS_PASSED"
