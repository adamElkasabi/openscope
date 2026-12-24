from __future__ import annotations

from openscope.reporting.composition import to_xbrl
from openscope.reporting.domain.models import Disclosure
from tests.support.builders.xbrl_v2.sample import sample


def make(d: Disclosure | None = None) -> str:
    return to_xbrl(d or sample(), "Example & Sons", "https://example.org/entities")
