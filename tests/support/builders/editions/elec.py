from __future__ import annotations

from datetime import date

from openscope.accounting.domain.models import ActivityRecord
from openscope.shared.reporting import Scope
from tests.support.builders.editions.constants import GRID


def _elec(year: int | None, qty: float = 1000) -> ActivityRecord:
    period = {"period_end": date(year, 12, 31)} if year else {}
    return ActivityRecord(activity_id=f"el-{year}", quantity=qty, unit="kWh",
                          scope=Scope.SCOPE_2, factor_id=GRID, **period)  # fmt: skip
