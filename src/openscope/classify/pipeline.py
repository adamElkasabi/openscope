"""Compatibility aliases for the canonical classification application functions."""

from openscope.classify.application.classify_ledger import UNCLASSIFIED as UNCLASSIFIED
from openscope.classify.application.classify_ledger import PipelineConfig as PipelineConfig
from openscope.classify.application.classify_ledger import classify_ledger as classify_ledger
from openscope.classify.application.classify_ledger import status_for as status_for
from openscope.classify.application.classify_ledger import summarise as summarise

__all__ = ["PipelineConfig", "UNCLASSIFIED", "status_for", "classify_ledger", "summarise"]
