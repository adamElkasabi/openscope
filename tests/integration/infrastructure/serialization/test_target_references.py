from __future__ import annotations

import json

from openscope.infrastructure.serialization import planning_targets as targets__planning_targets
from tests.support.builders.targets.build import _build


def test_renderers() -> None:
    d = _build()
    md = targets__planning_targets.to_markdown(d)
    assert "| Scope 1 and 2 (combined) | 2025 | 100.0 | 2030 | 79.0 | 21.0% |" in md
    assert "## Decarbonisation levers and their contributions in 2035 (§34(f))" in md
    assert "gross" in md
    rows = targets__planning_targets.to_csv(d).splitlines()
    assert rows[0] == "section,boundary,item,year,value,unit,reference"
    assert 'target,Scope 3,target value,2035,75.000,tCO2e,"E1-4 §34(a),(d)"' in rows
    data = json.loads(targets__planning_targets.to_json(d))
    assert data["targets"][0]["key"] == "scope12" and data["checks"][0]["level"] == "warning"
