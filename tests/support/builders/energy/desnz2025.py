import pytest

from openscope import (
    FactorRegistry,
)


@pytest.fixture(scope="module")
def desnz2025() -> FactorRegistry:
    return FactorRegistry.dataset("desnz-2025")
