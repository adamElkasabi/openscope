from __future__ import annotations

from openscope.pcaf.application import calculate_portfolio as pcaf__calculate_portfolio
from openscope.pcaf.schemas import v2 as pcaf__v2
from tests.support.contracts.types import JsonObject


def calc(p: JsonObject) -> JsonObject:
    return pcaf__calculate_portfolio.calculate(pcaf__v2.Portfolio.model_validate(p))
