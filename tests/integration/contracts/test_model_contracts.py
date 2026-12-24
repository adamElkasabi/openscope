"""Pre-migration schema, JSON and genuine pickle contracts for domain model moves."""

import copy
import importlib
import json
import pickle
from enum import Enum
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel

import openscope
from openscope.accounting.domain import models as legacy__models
from openscope.accounting.domain.models import ActivityRecord, EmissionResult
from openscope.factors.domain.models import EmissionFactor, FactorStatus
from openscope.shared.reporting import (
    CalculationMethod,
    EnergySource,
    Scope,
    Scope2Method,
    Scope3Category,
)
from tests.support.contracts.compatibility import assert_deleted_module, historical_pickle_boundary

_MODELS: tuple[type[BaseModel], ...] = (EmissionFactor, ActivityRecord, EmissionResult)
_ENUMS: tuple[type[Enum], ...] = (
    Scope,
    Scope3Category,
    CalculationMethod,
    Scope2Method,
    FactorStatus,
    EnergySource,
)
_ADDED_DESCRIPTIONS = {
    "Scope": "The three corporate greenhouse-gas inventory scopes.",
    "Scope2Method": "Location- and market-based approaches to Scope 2 accounting.",
    "FactorStatus": "Provenance category of a reference, illustrative or user-supplied factor.",
}


@pytest.fixture(scope="module")
def baseline() -> dict[str, Any]:
    # Fixed trusted repository fixture captured at 1394bf9, before implementation.
    value: object = json.loads((Path(__file__).parent / "fixtures/models-before.json").read_text())
    assert isinstance(value, dict)
    return value


@pytest.mark.parametrize("model", _MODELS)
def test_schema_preserves_every_field_constraint_and_only_adds_enum_docs(
    model: type[BaseModel], baseline: dict[str, Any]
) -> None:
    schema = copy.deepcopy(model.model_json_schema())
    before = baseline["schemas"][model.__name__]
    for name, description in _ADDED_DESCRIPTIONS.items():
        if name in schema.get("$defs", {}):
            definition = schema["$defs"][name]
            assert definition["description"] == description
            assert "description" not in before["$defs"][name]
            del definition["description"]
    if model is ActivityRecord:
        assert before["description"] == (
            "One line of activity data: a fuel bill, a meter reading, a ledger line…"
        )
        assert schema["description"] == (
            "One line of activity data: a fuel bill, a meter reading, or a ledger line."
        )
        schema["description"] = before["description"]
    assert schema == before


@pytest.mark.parametrize("model", _MODELS)
def test_historical_json_and_pickles_resolve_to_canonical_models(
    model: type[BaseModel], baseline: dict[str, Any]
) -> None:
    name = model.__name__
    value = model.model_validate(baseline["instances"][name])
    assert value.model_dump(mode="json") == baseline["instances"][name]
    assert model.model_validate_json(value.model_dump_json()) == value
    restored = historical_pickle_boundary(baseline["legacy_pickles"][name])
    if restored is None:
        return
    assert type(restored) is model
    assert restored.model_dump(mode="json") == value.model_dump(mode="json")
    assert pickle.loads(pickle.dumps(value)) == value


@pytest.mark.parametrize("enum_type", _ENUMS)
def test_enum_serialization_and_legacy_identity(
    enum_type: type[Enum], baseline: dict[str, Any]
) -> None:
    assert {item.name: item.value for item in enum_type} == baseline["enums"][enum_type.__name__]
    assert getattr(legacy__models, enum_type.__name__) is enum_type
    for item in enum_type:
        assert pickle.loads(pickle.dumps(item)) is item


def test_public_library_and_legacy_model_aliases_keep_class_identity() -> None:
    for value in (*_MODELS, *_ENUMS):
        assert getattr(importlib.import_module(value.__module__), value.__name__) is value
        if value.__name__ in openscope.__all__:
            assert getattr(openscope, value.__name__) is value
    assert_deleted_module("openscope.models")


def test_all_category_labels_match_pre_migration_contract(baseline: dict[str, Any]) -> None:
    assert {str(item.value): item.label for item in Scope3Category} == baseline["labels"]
