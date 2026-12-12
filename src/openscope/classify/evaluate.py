"""Compatibility aliases for evaluation policy and lazy label-file loading."""

from __future__ import annotations

from pathlib import Path

from openscope.classify.domain.evaluation import EvalReport as EvalReport
from openscope.classify.domain.evaluation import evaluate as evaluate

__all__ = ["EvalReport", "evaluate", "read_labels"]


def read_labels(path: str | Path) -> dict[str, str]:
    """Read labels through the explicit file adapter."""
    from openscope.infrastructure.files.classification_evaluation import read_labels as read

    return read(path)
