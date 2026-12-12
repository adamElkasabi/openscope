"""Pure labelled-ledger evaluation; no label-file reads or model calls."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

from openscope.classify.domain.models import ClassifiedLine, Decision, Status

__all__ = ["EvalReport", "label_key", "evaluate"]


@dataclass
class EvalReport:
    """Mutable evaluation metrics for explicit labelled decisions, not assurance."""

    labelled: int
    accuracy: float
    coverage: float
    auto_precision: float | None
    per_category: dict[str, dict[str, float]]
    errors: list[tuple[str, str, str]]  # (line_id, expected, predicted)

    def as_dict(self) -> dict[str, object]:
        """Return the existing rounded report fields and ordered error records."""
        return {
            "labelled": self.labelled,
            "accuracy": round(self.accuracy, 4),
            "coverage": round(self.coverage, 4),
            "auto_accept_precision": None
            if self.auto_precision is None
            else round(self.auto_precision, 4),
            "per_category": self.per_category,
            "errors": [{"line_id": a, "expected": b, "predicted": c} for a, b, c in self.errors],
        }


def label_key(decision: str, category: str) -> str:
    """Return the historical decision/category label used by ledger evaluation."""
    return "exclude" if decision == "exclude" else f"cat{category}" if category else decision


def evaluate(classified: Sequence[ClassifiedLine], labels: dict[str, str]) -> EvalReport:
    """Evaluate matching labelled lines using existing accuracy/coverage definitions."""
    rows = [c for c in classified if c.line.line_id in labels]
    if not rows:
        raise ValueError("No overlap between classified lines and labels")

    def predicted(c: ClassifiedLine) -> str:
        cl = c.classification
        if cl.decision == Decision.EXCLUDE:
            return "exclude"
        if cl.decision == Decision.CLASSIFY and cl.scope3_category:
            return f"cat{int(cl.scope3_category)}"
        return "unsure"

    correct = sum(predicted(c) == labels[c.line.line_id] for c in rows)
    auto = [c for c in rows if c.status in (Status.AUTO_ACCEPTED, Status.EXCLUDED)]
    auto_correct = sum(predicted(c) == labels[c.line.line_id] for c in auto)

    tp: dict[str, int] = defaultdict(int)
    fp: dict[str, int] = defaultdict(int)
    fn: dict[str, int] = defaultdict(int)
    errors = []
    for c in rows:
        exp, got = labels[c.line.line_id], predicted(c)
        if exp == got:
            tp[exp] += 1
        else:
            fn[exp] += 1
            fp[got] += 1
            errors.append((c.line.line_id, exp, got))

    per_cat = {}
    for k in sorted(set(tp) | set(fn)):
        p_den, r_den = tp[k] + fp[k], tp[k] + fn[k]
        per_cat[k] = {
            "precision": round(tp[k] / p_den, 3) if p_den else 0.0,
            "recall": round(tp[k] / r_den, 3) if r_den else 0.0,
            "support": r_den,
        }

    return EvalReport(
        labelled=len(rows),
        accuracy=correct / len(rows),
        coverage=len(auto) / len(rows),
        auto_precision=auto_correct / len(auto) if auto else None,
        per_category=per_cat,
        errors=errors,
    )
