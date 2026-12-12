"""CSV label reader for deterministic classification evaluation."""

from __future__ import annotations

import csv
from pathlib import Path

from openscope.classify.domain.evaluation import label_key

__all__ = ["read_labels"]


def read_labels(path: str | Path) -> dict[str, str]:
    """Read BOM-tolerant labels with historical whitespace and duplicate-ID behavior."""
    with Path(path).open(newline="", encoding="utf-8-sig") as fh:
        return {
            r["line_id"]: label_key(r["expected_decision"].strip(), r["expected_category"].strip())
            for r in csv.DictReader(fh)
        }
