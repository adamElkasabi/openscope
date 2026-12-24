from typing import Any

from openscope.classify import (
    LedgerLine,
)


def line(i: str = "L1", **kw: Any) -> LedgerLine:
    base: dict[str, Any] = {"line_id": i, "amount": 100.0, "currency": "USD"}
    return LedgerLine.model_validate(base | kw)
