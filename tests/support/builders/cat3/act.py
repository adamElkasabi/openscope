from __future__ import annotations

from openscope.accounting.domain.models import ActivityRecord
from openscope.shared.reporting import Scope


def _act(aid: str, qty: float, unit: str, scope: int, fid: str, **kw: object) -> ActivityRecord:
    return ActivityRecord(activity_id=aid, quantity=qty, unit=unit, scope=Scope(scope),
                          factor_id=fid, **kw)  # fmt: skip
