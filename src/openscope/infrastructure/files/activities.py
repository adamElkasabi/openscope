"""Activity CSV parsing with the existing BOM, row, whitespace and validation-error policy."""

from __future__ import annotations

import csv
from pathlib import Path

from pydantic import ValidationError

from openscope.accounting.domain.models import ActivityRecord
from openscope.shared.errors import OpenScopeError

__all__ = ["ACTIVITY_COLUMNS", "read_activities"]

ACTIVITY_COLUMNS = [
    "activity_id",
    "description",
    "quantity",
    "unit",
    "scope",
    "scope3_category",
    "scope2_method",
    "factor_id",
    "method",
    "period_start",
    "period_end",
    "site",
    "supplier",
]


def read_activities(path: str | Path) -> list[ActivityRecord]:
    """Read activity data from CSV. Raises with the offending line number on bad rows."""
    path = Path(path)
    out: list[ActivityRecord] = []
    with path.open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        missing = {"activity_id", "quantity", "unit", "scope"} - set(reader.fieldnames or [])
        if missing:
            raise OpenScopeError(f"{path}: missing required columns {sorted(missing)}")
        for line, row in enumerate(reader, start=2):
            data = {k: v.strip() for k, v in row.items() if k and v is not None and v.strip()}
            try:
                out.append(ActivityRecord.model_validate(data))
            except ValidationError as exc:
                raise OpenScopeError(f"{path}:{line}: {exc}") from exc
    return out
