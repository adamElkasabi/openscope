import pytest

from openscope import Calculator, Inventory
from openscope.infrastructure.files.activities import read_activities
from tests.support.builders.inventory_and_io.constants import DEMO


@pytest.fixture
def inventory() -> Inventory:
    batch = Calculator(reporting_year=2025).calculate_many(read_activities(DEMO))
    assert batch.ok, batch.errors
    return Inventory(batch.results)
