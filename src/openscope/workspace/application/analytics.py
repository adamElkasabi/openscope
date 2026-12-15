"""Transport-independent analytics projection; rounding/ordering/headline selection unchanged."""

from collections import defaultdict
from typing import Any

from openscope.accounting.domain.calculator import BatchResult
from openscope.accounting.domain.inventory import Inventory


def analytics(inv: Inventory, batch: BatchResult) -> dict[str, Any]:
    """Run the existing analytics sequence with explicit consumed dependencies."""
    s = inv.summary()
    headline = inv.headline_results()
    total_kg = sum(r.co2e_kg for r in headline) or 1.0
    dq: dict[int, list[float]] = defaultdict(lambda: [0.0, 0.0])
    methods: dict[str, float] = defaultdict(float)
    for r in headline:
        dq[r.data_quality_score][0] += r.co2e_kg / 1000
        dq[r.data_quality_score][1] += 1
        methods[r.method.value] += r.co2e_kg / 1000
    return dict(
        totals=dict(
            scope1_tco2e=s["scope1_tco2e"],
            scope2_location_tco2e=s["scope2_location_tco2e"],
            scope2_market_tco2e=s["scope2_market_tco2e"],
            scope2_market_fallback_sites=s["scope2_market_fallback_sites"],
            scope3_tco2e=s["scope3_tco2e"],
            scope3_by_category=[
                dict(category=int(c), label=c.label, tco2e=round(v, 3))
                for c, v in inv.scope3_by_category_t().items()
            ],
            total_tco2e=s["total_tco2e"],
            data_quality_score=s["data_quality_score"],
            illustrative_factor_share=s["illustrative_factor_share"],
            line_items=s["line_items"],
        ),
        hotspots=[
            dict(
                activity_id=r.activity_id,
                description="",
                scope=int(r.scope),
                scope3_category=int(r.scope3_category) if r.scope3_category else None,
                tco2e=round(r.co2e_t, 3),
                share=round(r.co2e_kg / total_kg, 4),
            )
            for r in inv.hotspots(10)
        ],
        data_quality=[
            dict(score=k, tco2e=round(v[0], 3), lines=int(v[1])) for k, v in sorted(dq.items())
        ],
        by_method=[
            dict(method=k, tco2e=round(v, 3))
            for k, v in sorted(methods.items(), key=lambda kv: -kv[1])
        ],
        errors=[dict(activity_id=e.activity_id, message=e.message) for e in batch.errors],
    )
