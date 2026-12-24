from __future__ import annotations

from typing import Any

from openscope import EmissionFactor


def factor(**kwargs: Any) -> EmissionFactor:
    return EmissionFactor(
        factor_id="ref",
        name="Synthetic independent reference",
        activity_unit="kg",
        source="Hand-calculated audit case",
        **kwargs,
    )
