import pytest

from openscope import FactorRegistry
from tests.support.builders.classify.constants import SPEND


@pytest.fixture(scope="module")
def registry() -> FactorRegistry:
    return (
        FactorRegistry.bundled()
        .merge(FactorRegistry.from_csv(SPEND))
        .merge(FactorRegistry.dataset("useeio-1.3"))
    )
