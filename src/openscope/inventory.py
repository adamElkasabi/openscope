"""Compatibility alias for the canonical accounting inventory.

Aggregation policy lives in accounting.domain.inventory. Explicit legacy imports
and historical Inventory pickle lookups resolve to that one class.
"""

from openscope.accounting.domain.inventory import Inventory as Inventory

__all__ = ["Inventory"]
