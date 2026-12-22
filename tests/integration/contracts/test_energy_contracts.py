"""Original energy components, completeness properties and disclosure output hashes."""

import dataclasses
import hashlib
import json
import pickle
from pathlib import Path
from typing import Any

import pytest
from support_step13 import historical_pickle_boundary

from openscope.accounting.domain import energy
from openscope.accounting.domain import energy as legacy__energy
from openscope.accounting.domain.inventory import Inventory
from openscope.accounting.domain.models import EmissionResult
from openscope.infrastructure.serialization.disclosure import to_csv as to_csv
from openscope.infrastructure.serialization.disclosure import to_json as to_json
from openscope.infrastructure.serialization.disclosure import to_markdown as to_markdown
from openscope.reporting.application.build_disclosure import build as build
from openscope.reporting.domain.models import Period as Period
from openscope.shared.reporting import Scope

_BASELINE: dict[str, Any] = json.loads(
    (Path(__file__).parent / "fixtures/energy-before.json").read_text()
)


@pytest.mark.parametrize("case", _BASELINE["cases"], ids=lambda case: str(case["name"]))
def test_original_energy_snapshot_and_downstream_reports(case: dict[str, Any]) -> None:
    inventory = Inventory(EmissionResult.model_validate(row) for row in case["results"])
    grid = energy.GridMix(*case["grid"]) if case["grid"] else None
    mix = energy.energy_mix(inventory, grid)
    actual = {
        "fields": dataclasses.asdict(mix),
        "properties": {name: getattr(mix, name) for name in case["expected"]["properties"]},
        "biogenic": {str(scope.value): energy.biogenic_t(inventory, scope) for scope in Scope},
    }
    assert actual == case["expected"]
    if "disclosure_sha256" in case:
        report = build(
            Period(inventory, 2025),
            prior=Period(inventory, 2024),
            base=Period(inventory, 2023),
            net_revenue=1_000_000,
            revenue_currency="EUR",
            grid_mix=grid,
        )
        assert {
            name: hashlib.sha256(function(report).encode()).hexdigest()
            for name, function in [("json", to_json), ("csv", to_csv), ("markdown", to_markdown)]
        } == case["disclosure_sha256"]


def test_legacy_energy_exports_are_exact_aliases_and_old_pickles_load() -> None:
    assert set(legacy__energy.__all__) == set(energy.__all__)
    for name in energy.__all__:
        assert getattr(legacy__energy, name) is getattr(energy, name)
    for name, payload in _BASELINE["legacy_pickles"].items():
        value = historical_pickle_boundary(payload)
        if value is None:
            continue
        assert type(value) is getattr(energy, name)
        assert dataclasses.asdict(pickle.loads(pickle.dumps(value))) == dataclasses.asdict(value)
