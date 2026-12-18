"""Result CSV output with existing column order, line endings, precision and iteration effects."""

from __future__ import annotations

import csv
import json
from collections.abc import Iterable
from pathlib import Path

from openscope.accounting.domain.models import EmissionResult

__all__ = ["RESULT_COLUMNS", "write_results"]

RESULT_COLUMNS = [
    "activity_id",
    "scope",
    "scope3_category",
    "scope2_method",
    "method",
    "quantity",
    "unit",
    "factor_id",
    "factor_source",
    "factor_status",
    "gwp_set",
    "co2e_kg",
    "data_quality_score",
    "gas_kg",
    "trace",
]


def write_results(results: Iterable[EmissionResult], path: str | Path) -> None:
    """Write original columns and rounding, retaining streaming/truncation/failure semantics."""
    with Path(path).open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=RESULT_COLUMNS)
        writer.writeheader()
        for r in results:
            writer.writerow(
                {
                    "activity_id": r.activity_id,
                    "scope": int(r.scope),
                    "scope3_category": int(r.scope3_category) if r.scope3_category else "",
                    "scope2_method": r.scope2_method.value if r.scope2_method else "",
                    "method": r.method.value,
                    "quantity": r.quantity,
                    "unit": r.unit,
                    "factor_id": r.factor_id,
                    "factor_source": r.factor_source,
                    "factor_status": r.factor_status.value,
                    "gwp_set": r.gwp_set,
                    "co2e_kg": round(r.co2e_kg, 6),
                    "data_quality_score": r.data_quality_score,
                    "gas_kg": json.dumps({k: round(v, 9) for k, v in r.gas_kg.items()}),
                    "trace": " | ".join(r.trace),
                }
            )
