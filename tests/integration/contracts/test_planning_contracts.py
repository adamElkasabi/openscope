"""Exact original planning outputs, schemas, rejections and genuine old pickles."""

import dataclasses
import gzip
import json
import pickle
import sys
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel, ValidationError

from openscope.accounting.domain.inventory import Inventory
from openscope.accounting.domain.models import EmissionResult
from openscope.infrastructure.serialization import planning_targets as targets__planning_targets
from openscope.planning.domain import models as pathway__models
from openscope.planning.domain import pathways as pathway__pathways
from openscope.planning.domain import targets as targets__targets
from tests.support.contracts.compatibility import historical_pickle_boundary

_VERSION = f"{sys.version_info.major}.{sys.version_info.minor}"
_BASELINE: dict[str, Any] = json.loads(
    gzip.decompress(
        (Path(__file__).parent / f"fixtures/planning-before-{_VERSION}.json.gz").read_bytes()
    )
)


@pytest.mark.parametrize("case", _BASELINE["cases"], ids=lambda case: str(case["name"]))
def test_original_pathway_and_downstream_target_outputs(case: dict[str, Any]) -> None:
    inventory = Inventory(EmissionResult.model_validate(row) for row in case["rows"])
    scenario = pathway__models.Scenario.model_validate(case["scenario"])
    inventory_before = [row.model_dump(mode="json") for row in inventory.results]
    scenario_before = scenario.model_dump(mode="json")
    result = pathway__pathways.run(inventory, scenario, case["descriptions"])
    assert dataclasses.asdict(result) == case["expected"]["result"]
    report = targets__targets.build(inventory, scenario, result, case["reporting_year"])
    assert report.as_dict() == case["expected"]["targets"]
    assert {
        name: function(report)
        for name, function in [
            ("json", targets__planning_targets.to_json),
            ("csv", targets__planning_targets.to_csv),
            ("markdown", targets__planning_targets.to_markdown),
        ]
    } == case["expected"]["renderers"]
    assert [row.model_dump(mode="json") for row in inventory.results] == inventory_before
    assert scenario.model_dump(mode="json") == scenario_before


@pytest.mark.parametrize("case", _BASELINE["invalid"], ids=lambda case: str(case["name"]))
def test_original_scenario_rejections(case: dict[str, Any]) -> None:
    with pytest.raises(ValidationError) as caught:
        pathway__models.Scenario.model_validate(case["scenario"])
    actual = caught.value.errors(include_url=False, include_context=False)
    assert json.loads(json.dumps(actual)) == case["errors"]


@pytest.mark.parametrize("name", ["LeverSelector", "Lever", "Scenario"])
def test_original_public_model_schemas_are_exact(name: str) -> None:
    assert getattr(pathway__models, name).model_json_schema() == _BASELINE["schemas"][name]


@pytest.mark.parametrize("name", list(_BASELINE["pickles"]))
def test_genuine_original_planning_and_report_pickles(name: str) -> None:
    value = historical_pickle_boundary(_BASELINE["pickles"][name])
    if value is None:
        return
    module = (
        pathway__pathways
        if name
        in {"selector", "lever", "scenario", "lever_result", "group_result", "pathway_result"}
        else targets__targets
    )
    assert type(value) is getattr(module, type(value).__name__)
    restored = pickle.loads(pickle.dumps(value, protocol=4))
    assert type(restored) is type(value)
    if isinstance(value, BaseModel):
        assert restored.model_dump() == value.model_dump()
    elif dataclasses.is_dataclass(value) and not isinstance(value, type):
        assert dataclasses.asdict(restored) == dataclasses.asdict(value)
    else:
        assert restored is value
