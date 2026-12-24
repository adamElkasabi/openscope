from __future__ import annotations

import pytest

from openscope.factors import FactorRegistry


@pytest.fixture(scope="module")
def desnz() -> FactorRegistry:
    return FactorRegistry.dataset("desnz")
