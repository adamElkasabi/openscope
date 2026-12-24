from __future__ import annotations

import csv
import io

import pytest

from openscope.infrastructure.serialization.disclosure import to_csv, to_markdown
from openscope.reporting.application.build_disclosure import build
from tests.support.builders.reporting import period


def test_renderers() -> None:
    d = build(period(100, 50, 200), prior=period(120, 60, 220, year=2024))
    data = list(csv.DictReader(io.StringIO(to_csv(d))))
    s1 = next(x for x in data if x["key"] == "scope1")
    assert float(s1["N 2025"]) == 100 and float(s1["% N / N-1"]) == pytest.approx(-16.67, abs=0.01)
    md = to_markdown(d)
    assert (
        md.startswith("# ESRS E1")
        and "## E1-6 Gross Scopes" in md
        and "| 2024 | 2025 |" in md
        and "## Readiness checks" in md
    )
