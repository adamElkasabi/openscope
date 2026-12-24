from __future__ import annotations

from typing import Any

from tests.support.contracts.types import JsonObject


def exposure(**kw: Any) -> JsonObject:
    return dict(
        id="loan-1",
        name="Borrower",
        asset_class="business_loans_unlisted_equity",
        outstanding_amount=100,
        denominator_type="total_equity_plus_debt",
        denominator_amount=1000,
        scope1_tco2e=1000,
        scope2_tco2e=200,
        scope3_tco2e=3000,
        data_quality_score=2,
        emissions_year=2025,
        source="Assured annual report",
        **kw,
    )
