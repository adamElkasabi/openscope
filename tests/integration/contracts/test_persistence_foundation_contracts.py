"""Frozen pre-11a schema, runtime, migration, RLS SQL and historical identity contracts."""

import base64
import gzip
import inspect
import json
import pickle
from pathlib import Path
from typing import Any

import pytest
from support_persistence_contracts import initialize_probe, rls_probe, runtime_probe, schema_probe

from openscope.api import db, rls

_BASELINE: dict[str, Any] = json.loads(
    gzip.decompress(
        (Path(__file__).parent / "fixtures/persistence-foundations-before.json.gz").read_bytes()
    )
)


def test_original_schema_metadata_and_dual_dialect_ddl() -> None:
    assert schema_probe() == _BASELINE["schema"]


@pytest.mark.parametrize("mode", _BASELINE["initialization"])
def test_original_initialization_sql_and_historical_rows(mode: str) -> None:
    assert initialize_probe(mode) == _BASELINE["initialization"][mode]


@pytest.mark.parametrize("mode", _BASELINE["runtime"])
def test_original_tenant_session_and_transaction_behavior(mode: str) -> None:
    assert runtime_probe(mode) == _BASELINE["runtime"][mode]


@pytest.mark.parametrize("mode", _BASELINE["rls"])
def test_original_rls_statements_and_runtime_rejections(mode: str) -> None:
    assert rls_probe(mode) == _BASELINE["rls"][mode]


@pytest.mark.parametrize("name", _BASELINE["signatures"])
def test_original_persistence_signatures(name: str) -> None:
    owner, attr = name.split(".")
    assert (
        str(inspect.signature(getattr(db if owner == "db" else rls, attr)))
        == _BASELINE["signatures"][name]
    )


@pytest.mark.parametrize("name", _BASELINE["old_pickles"])
def test_genuine_pre_edit_orm_pickle_resolves_same_compatible_class(name: str) -> None:
    case = _BASELINE["old_pickles"][name]
    obj = pickle.loads(base64.b64decode(case["pickle"]))
    assert type(obj) is getattr(db, name)
    assert getattr(obj, case["key"]) == case["value"]
    assert inspect.getmodule(type(obj)) is not None


@pytest.mark.parametrize("name", _BASELINE["old_function_pickles"])
def test_genuine_pre_edit_function_class_pickle_resolves_same_export(name: str) -> None:
    assert pickle.loads(base64.b64decode(_BASELINE["old_function_pickles"][name])) is getattr(
        db, name
    )
