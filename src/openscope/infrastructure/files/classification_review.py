"""Review CSV and audit JSONL adapters; preserve order, encoding, origins and bytes."""

from __future__ import annotations

import csv
import json
from collections.abc import Sequence
from datetime import date
from pathlib import Path

from openscope.classify.domain.models import (
    Classification,
    ClassifiedLine,
    Decision,
    LedgerLine,
    Source,
    Status,
)
from openscope.classify.domain.review import REVIEW_COLUMNS
from openscope.shared.errors import OpenScopeError
from openscope.shared.reporting import Scope3Category

__all__ = ["write_review_csv", "read_review_csv", "append_audit_log"]

_STATUS_ORDER = {Status.NEEDS_REVIEW: 0, Status.AUTO_ACCEPTED: 1, Status.EXCLUDED: 2}


def write_review_csv(classified: Sequence[ClassifiedLine], path: str | Path) -> None:
    """Write the historical review CSV sorted by status then descending absolute spend."""
    rows = sorted(classified, key=lambda c: (_STATUS_ORDER.get(c.status, 3), -abs(c.line.amount)))
    with Path(path).open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=REVIEW_COLUMNS, lineterminator="\n")
        w.writeheader()
        for c in rows:
            ln, cl = c.line, c.classification
            w.writerow(
                {
                    "line_id": ln.line_id,
                    "date": ln.date.isoformat() if ln.date else "",
                    "supplier": ln.supplier,
                    "description": ln.description,
                    "account": ln.account,
                    "account_name": ln.account_name,
                    "amount": ln.amount,
                    "currency": ln.currency,
                    "status": c.status.value,
                    "decision": cl.decision.value,
                    "scope3_category": int(cl.scope3_category) if cl.scope3_category else "",
                    "factor_id": cl.factor_id or "",
                    "confidence": f"{cl.confidence:.2f}",
                    "source": cl.source.value,
                    "rationale": cl.rationale,
                    "review_action": "",
                    "review_category": "",
                    "review_factor_id": "",
                    "review_note": "",
                }
            )


def read_review_csv(path: str | Path) -> list[tuple[ClassifiedLine, dict[str, str]]]:
    """Read BOM-tolerant review CSV, preserving original row validation and origins."""
    out = []
    with Path(path).open(newline="", encoding="utf-8-sig") as fh:
        for n, row in enumerate(csv.DictReader(fh), start=2):
            try:
                line = LedgerLine(
                    line_id=row["line_id"],
                    description=row["description"],
                    supplier=row["supplier"],
                    amount=float(row["amount"]),
                    currency=row["currency"],
                    account=row["account"],
                    account_name=row["account_name"],
                    date=date.fromisoformat(row["date"]) if row["date"] else None,
                )
                cat = row["scope3_category"].strip()
                cl = Classification(
                    decision=Decision(row["decision"]),
                    scope3_category=Scope3Category(int(cat)) if cat else None,
                    factor_id=row["factor_id"].strip() or None,
                    confidence=float(row["confidence"]),
                    source=Source(row["source"]),
                    rationale=row["rationale"],
                )
                status = Status(row["status"])
            except (KeyError, ValueError) as exc:
                raise OpenScopeError(f"{path}:{n}: invalid review row: {exc}") from exc
            review = {
                k: (row.get(k) or "").strip() for k in REVIEW_COLUMNS if k.startswith("review_")
            }
            out.append((ClassifiedLine(line=line, classification=cl, status=status), review))
    return out


def append_audit_log(entries: Sequence[dict[str, object]], path: str | Path) -> None:
    """Append UTF-8 JSONL records; append mode alone is not tamper-proof storage."""
    with Path(path).open("a", encoding="utf-8") as fh:
        for e in entries:
            fh.write(json.dumps(e, ensure_ascii=False) + "\n")
