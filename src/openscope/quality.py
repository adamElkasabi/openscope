"""Compatibility aliases for :mod:`openscope.accounting.domain.quality`.

The original direct scoring functions remain the exact same public objects.
New internal consumers import accounting-owned policy rather than the root facade.
"""

from openscope.accounting.domain.quality import score, weighted_score

__all__ = ["score", "weighted_score"]
