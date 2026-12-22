"""Fresh-process canonical imports protect against facade cycles after Step 13."""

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
            "openscope",
            "openscope.factors.domain.models",
        ),
        ("openscope", "openscope.factors.domain.models", "openscope.shared.reporting"),
    ],
)
def test_model_imports_in_fresh_process(order: tuple[str, ...]) -> None:
    code = f"""
import importlib
import importlib.util
for name in {order!r}:
    importlib.import_module(name)
import openscope
from openscope.accounting.domain.models import ActivityRecord, EmissionResult
from openscope.factors.domain.models import EmissionFactor, FactorStatus
from openscope.shared.reporting import Scope
assert openscope.ActivityRecord is ActivityRecord
assert openscope.EmissionResult is EmissionResult
assert openscope.EmissionFactor is EmissionFactor
assert openscope.FactorStatus is FactorStatus
assert openscope.Scope is Scope
assert importlib.util.find_spec("openscope.models") is None
print('FRESH_IMPORTS_PASSED')
"""
    result = subprocess.run(
        [sys.executable, "-I", "-c", code],
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.strip() == "FRESH_IMPORTS_PASSED"
