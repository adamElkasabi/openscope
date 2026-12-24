import pytest

from openscope import FactorRegistry


@pytest.fixture(scope="module")
def epa() -> FactorRegistry:
    return FactorRegistry.dataset("useeio-1.3")
