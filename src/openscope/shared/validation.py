"""Small shared readiness-message vocabulary, without report or framework policy.

Only the existing severity enum and message value live here. Domain-specific
checks, thresholds, messages and ordering remain with their owning feature.
"""

from dataclasses import dataclass
from enum import StrEnum

__all__ = ["Level", "Check"]


class Level(StrEnum):
    """Existing readiness severity identifiers, not assurance conclusions."""

    BLOCKER = "blocker"  # would not survive assurance
    WARNING = "warning"  # needs action or explanation
    INFO = "info"  # disclose / explain


@dataclass
class Check:
    """An existing severity, stable code and human-readable readiness message."""

    level: Level
    code: str
    message: str
