from __future__ import annotations

import copy

from tests.support.builders.pcaf_v2.constants import CASES
from tests.support.contracts.types import JsonObject


def case(name: str = "business_loans_unlisted_equity/reported") -> JsonObject:
    return copy.deepcopy(next(c["portfolio"] for c in CASES if c["id"] == name))
