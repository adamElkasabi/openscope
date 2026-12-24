from typing import Any


def result(lid: str, **kw: Any) -> dict[str, Any]:
    base = {
        "line_id": lid,
        "decision": "classify",
        "scope3_category": 1,
        "factor_id": "DEMO-SPEND-SOFTWARE",
        "confidence": 0.95,
        "rationale": "SaaS subscription",
    }
    return base | kw
