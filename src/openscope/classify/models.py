"""Compatibility aliases for classification-owned domain values."""

from openscope.classify.domain.models import Classification as Classification
from openscope.classify.domain.models import ClassifiedLine as ClassifiedLine
from openscope.classify.domain.models import Decision as Decision
from openscope.classify.domain.models import LedgerLine as LedgerLine
from openscope.classify.domain.models import Source as Source
from openscope.classify.domain.models import Status as Status

__all__ = ["LedgerLine", "Decision", "Source", "Status", "Classification", "ClassifiedLine"]
