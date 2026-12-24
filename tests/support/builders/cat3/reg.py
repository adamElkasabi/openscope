from __future__ import annotations

import pytest

from openscope.factors import FactorRegistry


@pytest.fixture(scope="module")
def reg() -> FactorRegistry:
    return FactorRegistry.bundled().merge(FactorRegistry.dataset("desnz-2025"))
