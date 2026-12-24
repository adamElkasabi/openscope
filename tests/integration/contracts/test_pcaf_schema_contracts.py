"""Exact pre-move PCAF contracts for historical v1 and explicit evidence-bearing v2."""

import gzip
import json
import pickle
import sys
from pathlib import Path
from typing import Any

import pytest
from pydantic import TypeAdapter, ValidationError

from openscope import pcaf
from openscope.infrastructure.files import pcaf_templates as _v2__pcaf_templates
from openscope.infrastructure.files import pcaf_templates as pcaf_v2__pcaf_templates
from openscope.pcaf.application import calculate_portfolio as pcaf_v2__calculate_portfolio
from openscope.pcaf.dispatch import calculate
from openscope.pcaf.domain import coverage as _v2__coverage
from openscope.pcaf.domain import coverage as pcaf_v2__coverage
from openscope.pcaf.schemas import v1, v2
from openscope.pcaf.schemas import v2 as pcaf_v2__v2
from tests.support.contracts.compatibility import historical_pickle_boundary

# Later interpreters use the newest frozen reference, without skipping assertions.
_VERSION = f"3.{min(sys.version_info.minor, 13)}"
_BASELINE: dict[str, Any] = json.loads(
    gzip.decompress(
        (Path(__file__).parent / f"fixtures/pcaf-before-{_VERSION}.json.gz").read_bytes()
    )
)


def _schema(version: int) -> type[v1.Portfolio] | type[v2.Portfolio]:
    return v1.Portfolio if version == 1 else v2.Portfolio


@pytest.mark.parametrize("case", _BASELINE["cases"], ids=lambda case: str(case["name"]))
def test_original_normalization_calculation_and_dispatch(case: dict[str, Any]) -> None:
    portfolio = _schema(case["version"]).model_validate(case["input"])
    assert portfolio.model_dump(mode="json") == case["dump"]
    assert calculate(portfolio) == case["expected"]
    if isinstance(portfolio, v1.Portfolio):
        assert pcaf.calculate(portfolio) == case["expected"]
        assert case["expected"]["schema_version"] == 1
        assert case["expected"]["calculation_complete"] is False
        assert "migration_required" in case["expected"]
    else:
        assert pcaf_v2__calculate_portfolio.calculate(portfolio) == case["expected"]
        assert case["expected"]["schema_version"] == 2
    assert case["expected"]["filing_compliant"] is False
    assert portfolio.model_dump(mode="json") == case["dump"]


@pytest.mark.parametrize("case", _BASELINE["invalid"], ids=lambda case: str(case["name"]))
def test_original_schema_rejections(case: dict[str, Any]) -> None:
    with pytest.raises(ValidationError) as caught:
        _schema(case["version"]).model_validate(case["input"])
    errors = caught.value.errors(include_url=False, include_context=False)
    assert json.loads(json.dumps(errors, default=str)) == case["errors"]


@pytest.mark.parametrize("key", list(_BASELINE["schemas"]))
def test_every_original_model_schema_is_exact(key: str) -> None:
    version, name = key.split(".")
    module = v1 if version == "v1" else v2
    assert getattr(module, name).model_json_schema() == _BASELINE["schemas"][key]


@pytest.mark.parametrize("case", _BASELINE["union_cases"])
def test_original_version_union_selection_and_rejection(case: dict[str, Any]) -> None:
    adapter = TypeAdapter(v2.Portfolio | v1.Portfolio)
    if "errors" in case["expected"]:
        with pytest.raises(ValidationError) as caught:
            adapter.validate_python(case["input"])
        errors = caught.value.errors(include_url=False, include_context=False)
        assert json.loads(json.dumps(errors, default=str)) == case["expected"]["errors"]
    else:
        value = adapter.validate_python(case["input"])
        assert (2 if isinstance(value, v2.Portfolio) else 1) == case["expected"]["version"]
        assert value.model_dump(mode="json") == case["expected"]["dump"]


@pytest.mark.parametrize("key", list(_BASELINE["pickles"]))
def test_genuine_original_model_pickles_and_canonical_round_trip(key: str) -> None:
    value = historical_pickle_boundary(_BASELINE["pickles"][key])
    if value is None:
        return
    version, name = key.split(".")
    module = v1 if version == "v1" else v2
    legacy = pcaf if version == "v1" else pcaf_v2__v2
    assert type(value) is getattr(module, name)
    assert getattr(legacy, name) is type(value)
    assert type(value).__module__ == module.__name__
    restored = pickle.loads(pickle.dumps(value, protocol=4))
    assert type(restored) is type(value)
    assert restored.model_dump(mode="json") == value.model_dump(mode="json")


def test_original_union_asset_coverage_and_template_contracts() -> None:
    assert TypeAdapter(v2.Portfolio | v1.Portfolio).json_schema() == _BASELINE["union_schema"]
    assert TypeAdapter(pcaf.AssetClass).json_schema() == _BASELINE["asset_schema"]
    assert (
        pcaf_v2__coverage.coverage_matrix()
        == _v2__coverage.coverage_matrix()
        == _BASELINE["coverage_matrix"]
    )
    assert (
        pcaf_v2__pcaf_templates.templates()
        == _v2__pcaf_templates.templates()
        == _BASELINE["templates"]
    )
