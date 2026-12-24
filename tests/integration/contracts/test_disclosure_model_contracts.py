"""Frozen pre-8a reports, metrics, renderers, errors and genuine legacy pickles."""

import dataclasses
import gzip
import json
import pickle
import sys
from pathlib import Path
from typing import Any

import pytest

from openscope.accounting.domain.energy import GridMix
from openscope.accounting.domain.inventory import Inventory
from openscope.accounting.domain.models import EmissionResult
from openscope.infrastructure.serialization import disclosure as legacy__disclosure
from openscope.reporting.application import build_disclosure as legacy__build_disclosure
from openscope.reporting.domain import models
from openscope.reporting.domain import models as legacy__models
from openscope.reporting.domain.metrics import inventory_metrics, metric_value
from tests.support.contracts.compatibility import (
    assert_native_signature,
    historical_pickle_boundary,
    native_export,
)

_BASELINE: dict[str, Any] = json.loads(
    gzip.decompress(
        (
            Path(__file__).parent / f"fixtures/disclosure/before-{sys.version_info.major}."
            f"{sys.version_info.minor}.json.gz"
        ).read_bytes()
    )
)


def _period(value: dict[str, Any]) -> models.Period:
    return models.Period(
        Inventory(EmissionResult.model_validate(r) for r in value["results"]),
        value["year"],
        value["gwp_set"],
        value["descriptions"],
    )


@pytest.mark.parametrize("case", _BASELINE["reports"], ids=lambda c: str(c["name"]))
def test_pre_extraction_complete_disclosure_contract(case: dict[str, Any]) -> None:
    payload = case["input"]
    current = _period(payload["current"])
    grid = GridMix(*payload["grid"]) if payload["grid"] else None
    report = legacy__build_disclosure.build(
        current,
        prior=_period(payload["prior"]) if payload["prior"] else None,
        base=_period(payload["base"]) if payload["base"] else None,
        grid_mix=grid,
        **payload["options"],
    )
    actual = {
        "dict": report.as_dict(),
        "json": legacy__disclosure.to_json(report),
        "csv": legacy__disclosure.to_csv(report),
        "markdown": legacy__disclosure.to_markdown(report),
        "metrics": inventory_metrics(current.inventory, payload["options"]["net_revenue"], grid),
    }
    # Normalize enum values without rounding floats or weakening text comparisons.
    assert json.loads(json.dumps(actual, allow_nan=False)) == case["expected"]
    assert type(report) is models.Disclosure
    assert all(type(row) is models.Row for row in report.rows)


@pytest.mark.parametrize("case", _BASELINE["invalid"], ids=lambda c: str(c["name"]))
def test_original_rejections_and_validation_order(case: dict[str, Any]) -> None:
    options: dict[str, Any] = {
        key: float(value)
        if key in {"net_revenue", "ets_share"} and isinstance(value, str)
        else value
        for key, value in case["options"].items()
    }
    with pytest.raises(ValueError) as error:
        legacy__build_disclosure.build(models.Period(Inventory([]), None), **options)
    assert type(error.value).__name__ == case["error_type"]
    assert str(error.value) == case["message"]


@pytest.mark.parametrize("case", _BASELINE["rows"])
def test_original_comparative_zero_and_absence_semantics(case: dict[str, Any]) -> None:
    row = models.Row("synthetic", "Synthetic", "Reference", "tCO2e", *case["values"])
    assert dataclasses.asdict(row) == case["dump"]
    assert row.change_vs_prior == case["change_vs_prior"]
    assert row.change_vs_base == case["change_vs_base"]


@pytest.mark.parametrize("name", _BASELINE["pickles"])
def test_original_pickle_resolves_to_canonical_type_and_round_trips(name: str) -> None:
    value = historical_pickle_boundary(_BASELINE["pickles"][name])
    if value is None:
        return
    assert type(value) is getattr(models, name)
    restored = pickle.loads(pickle.dumps(value))
    assert type(restored) is type(value)
    if name == "Period":
        assert restored.year == value.year
        assert restored.gwp_set == value.gwp_set
        assert restored.descriptions == value.descriptions
        assert restored.inventory.results == value.inventory.results
    elif name == "Disclosure":
        assert restored.as_dict() == value.as_dict()
        assert restored.as_dict() == _BASELINE["reports"][0]["expected"]["dict"]
    else:
        assert restored == value


def test_original_aliases_signatures_fields_and_sections() -> None:
    for name, signature in _BASELINE["signatures"].items():
        assert_native_signature("openscope.disclosure", name, signature)
    for name, fields in _BASELINE["fields"].items():
        assert native_export("openscope.disclosure", name) is getattr(models, name)
        assert [f.name for f in dataclasses.fields(getattr(models, name))] == fields
    assert legacy__models.Framework is models.Framework
    for name, canonical in [("_metrics", inventory_metrics), ("_value", metric_value)]:
        assert native_export("openscope.disclosure", name) is canonical
    assert _BASELINE["sections"] == legacy__disclosure.SECTION_TITLES


@pytest.mark.parametrize(
    ("metrics", "key", "expected"),
    [
        (None, "scope3_cat_1", None),
        ({}, "scope3_cat_1", 0.0),
        ({}, "scope1", None),
        ({"scope3_cat_1": None}, "scope3_cat_1", None),
        ({"scope3_cat_1": 3.0}, "scope3_cat_1", 3.0),
    ],
)
def test_missing_metric_and_absent_category_are_distinct(
    metrics: dict[str, float | None] | None, key: str, expected: float | None
) -> None:
    assert metric_value(metrics, key) == expected
