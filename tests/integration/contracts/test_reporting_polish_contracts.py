"""Genuine pre-polish tuple-plan pickles still render the exact original XML."""

import copy
import dataclasses
import gzip
import json
import pickle
from pathlib import Path
from typing import Any

import pytest

from openscope.infrastructure.serialization.xbrl_validation import validate_instance
from openscope.infrastructure.serialization.xbrl_xml import write_instance
from openscope.reporting.domain.models import Disclosure, Framework, Row
from openscope.reporting.domain.xbrl_facts import ExportFact, InstancePlan, plan_instance
from tests.support.contracts.compatibility import historical_pickle_boundary

_BASELINE: dict[str, Any] = json.loads(
    gzip.decompress(
        (Path(__file__).parent / "fixtures/reporting-polish-before.json.gz").read_bytes()
    )
)


@pytest.mark.parametrize("case", _BASELINE["cases"], ids=lambda c: str(c["name"]))
def test_original_plain_tuple_plan_pickle_remains_renderable(case: dict[str, Any]) -> None:
    plan = historical_pickle_boundary(case["pickle"])
    if plan is None:
        return
    assert type(plan) is InstancePlan
    assert all(type(fact) is tuple for fact in plan.facts)
    assert json.loads(json.dumps(dataclasses.asdict(plan))) == case["values"]
    xml = write_instance(plan, "ID", "https://example.org")
    assert xml == case["xml"]
    assert validate_instance(xml) == []
    assert write_instance(pickle.loads(pickle.dumps(plan)), "ID", "https://example.org") == xml


@pytest.mark.parametrize("case", _BASELINE["cases"], ids=lambda c: str(c["name"]))
def test_new_named_fact_plans_preserve_original_values_and_xml(case: dict[str, Any]) -> None:
    source = copy.deepcopy(
        json.loads(
            (
                Path(__file__).resolve().parents[3] / "examples/xbrl_validation_fixture.json"
            ).read_text()
        )
    )
    keys = {"scope1": {"scope1"}, "category": {"scope3_cat_1"}}.get(case["name"])
    source["framework"] = Framework(source["framework"])
    source["rows"] = [Row(**row) for row in source["rows"] if keys is None or row["key"] in keys]
    plan = plan_instance(Disclosure(**source), "ID", "https://example.org")
    assert all(type(fact) is ExportFact for fact in plan.facts)
    assert json.loads(json.dumps(dataclasses.asdict(plan))) == case["values"]
    assert write_instance(plan, "ID", "https://example.org") == case["xml"]
    restored = pickle.loads(pickle.dumps(plan))
    assert restored == plan and all(type(fact) is ExportFact for fact in restored.facts)
