from __future__ import annotations

from openscope.pcaf import Portfolio
from tests.support.builders.pcaf.exposure import exposure
from tests.support.contracts.types import JsonObject


def portfolio(exposures: list[JsonObject] | None = None) -> Portfolio:
    return Portfolio(
        name="Test", reporting_year=2025, currency="EUR", exposures=exposures or [exposure()]
    )
