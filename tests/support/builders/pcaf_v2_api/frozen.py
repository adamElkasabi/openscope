from __future__ import annotations

from tests.support.builders.pcaf_v2.case import case
from tests.support.contracts.types import JsonObject


def frozen() -> JsonObject:
    p = case("mortgages/building_energy_label")
    p["exposures"][0]["valuation"].update(
        basis="latest_property_value_frozen",
        as_of="2023-12-31",
        first_accounting_date="2023-12-31",
        fallback_reason="Origination value unavailable",
    )
    return p
