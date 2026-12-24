import pytest

from openscope import (
    Calculator,
    FactorRegistry,
)


@pytest.fixture
def calc() -> Calculator:
    return Calculator(FactorRegistry.bundled(), gwp_set="AR6", reporting_year=2025)
