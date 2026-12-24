from typing import Any

import pytest

from openscope import FactorRegistry
from tests.support.builders.classify.constants import SPEND


@pytest.fixture(scope="module")
def spend_factors() -> list[Any]:
    # the small illustrative catalogue keeps factor ids as a schema enum
    return list(FactorRegistry.from_csv(SPEND)) + [
        f for f in FactorRegistry.bundled() if f.activity_unit == "USD"
    ]
