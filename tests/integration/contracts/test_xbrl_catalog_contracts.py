"""Exact pre-8c catalog, profile rejections, old pickles, API and export payloads."""

import copy
import dataclasses
import gzip
import inspect
import io
import json
import pickle
import sys
import zipfile
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from support_step13 import assert_deleted_module, historical_pickle_boundary

from openscope.bootstrap import create_app as create_app
from openscope.infrastructure.serialization import xbrl_validation as xbrl__xbrl_validation
from openscope.infrastructure.system.settings import Settings as Settings
from openscope.reporting import composition as xbrl__composition
from openscope.reporting.domain import xbrl_catalog as catalog
from openscope.reporting.domain import xbrl_catalog as legacy__xbrl_catalog
from openscope.reporting.domain import xbrl_coverage as xbrl__xbrl_coverage
from openscope.reporting.domain.models import Disclosure, Framework, Row

_BASELINE: dict[str, Any] = json.loads(
    gzip.decompress(
        (
            Path(__file__).parent
            / "fixtures/xbrl-catalog"
            / f"before-{sys.version_info.major}.{sys.version_info.minor}.json.gz"
        ).read_bytes()
    )
)


def _disclosure(value: dict[str, Any]) -> Disclosure:
    data = copy.deepcopy(value)
    data["framework"] = Framework(data["framework"])
    data["rows"] = [Row(**row) for row in data["rows"]]
    return Disclosure(**data)


@pytest.mark.parametrize("case", _BASELINE["cases"], ids=lambda c: str(c["name"]))
def test_original_mapping_profile_and_downstream_export_contract(case: dict[str, Any]) -> None:
    report = _disclosure(case["input"])
    args = (report, "Synthetic & Entity", "https://example.org/entities")
    actual: dict[str, Any] = {
        "tagging": xbrl__xbrl_coverage.tagging_report(report),
        "validation": xbrl__composition.validation_report(*args),
    }
    expected = case["expected"]
    if "export_error" in expected:
        with pytest.raises(ValueError) as error:
            xbrl__composition.to_xbrl(*args)
        assert str(error.value) == expected["export_error"]
        with pytest.raises(ValueError) as error:
            xbrl__composition.export_bundle(*args)
        assert str(error.value) == expected["export_error"]
        actual["export_error"] = expected["export_error"]
    else:
        xml = xbrl__composition.to_xbrl(*args)
        actual["xml"] = xml
        actual["instance_errors"] = xbrl__xbrl_validation.validate_instance(xml)
        with zipfile.ZipFile(io.BytesIO(xbrl__composition.export_bundle(*args))) as archive:
            actual["bundle_members"] = archive.namelist()
            actual["bundle_payloads"] = {
                name: archive.read(name).decode() for name in archive.namelist()
            }
    # ZIP timestamps intentionally are not a deterministic contract; each payload is exact.
    assert json.loads(json.dumps(actual, allow_nan=False)) == expected


@pytest.mark.parametrize("case", _BASELINE["invalid"], ids=lambda c: str(c["taxonomy"]))
@pytest.mark.parametrize(
    "entrypoint",
    [
        "require_taxonomy",
        "tagging_report",
        "to_xbrl",
        "validation_report",
        "export_bundle",
    ],
)
def test_original_unsupported_taxonomies_fail_closed_at_every_entrypoint(
    case: dict[str, Any],
    entrypoint: str,
) -> None:
    identifier = case["taxonomy"]
    report = _disclosure(_BASELINE["cases"][0]["input"])
    with pytest.raises(ValueError) as error:
        if entrypoint == "require_taxonomy":
            catalog.require_taxonomy(identifier)
        elif entrypoint == "tagging_report":
            xbrl__xbrl_coverage.tagging_report(report, identifier)
        else:
            getattr(xbrl__composition, entrypoint)(report, "ID", "https://example.org", identifier)
    assert type(error.value).__name__ == case["errors"][entrypoint]["type"]
    assert str(error.value) == case["errors"][entrypoint]["message"]


@pytest.mark.parametrize("key", _BASELINE["pickles"])
def test_genuine_legacy_mapping_pickles_and_canonical_frozen_round_trip(key: str) -> None:
    mapping = historical_pickle_boundary(_BASELINE["pickles"][key])
    if mapping is None:
        return
    assert type(mapping) is catalog.Mapping
    restored = pickle.loads(pickle.dumps(mapping))
    assert type(restored) is catalog.Mapping
    assert mapping == restored
    assert (
        json.loads(json.dumps(dataclasses.asdict(mapping))) == _BASELINE["catalog"]["mappings"][key]
    )
    with pytest.raises(dataclasses.FrozenInstanceError):
        setattr(mapping, dataclasses.fields(mapping)[0].name, "Mutation must fail")


def test_original_catalog_bytes_constants_aliases_order_and_constructor() -> None:
    assert json.dumps(catalog.catalog(), indent=2) == _BASELINE["catalog_json"]
    for name, expected in _BASELINE["constants"].items():
        value = getattr(catalog, name)
        assert (sorted(value) if isinstance(value, frozenset) else value) == expected
    assert list(catalog.MAPPINGS) == _BASELINE["mapping_order"]
    assert len(catalog.MAPPINGS) == 35
    assert [f.name for f in dataclasses.fields(catalog.Mapping)] == _BASELINE["mapping_fields"]
    assert str(inspect.signature(catalog.Mapping)) == _BASELINE["mapping_signature"]
    assert_deleted_module("openscope.xbrl_catalog")
    for name in _BASELINE["exports"]:
        assert getattr(legacy__xbrl_catalog, name) is getattr(catalog, name)
    assert catalog.Mapping.__module__ == catalog.__name__
    catalog.require_taxonomy(catalog.TAXONOMY_ID)


def test_original_http_catalog_response_bytes(tmp_path: Path) -> None:
    app = create_app(
        Settings(db_url=f"sqlite:///{tmp_path}/test.db", datasets=[], auth_enabled=False)
    )
    try:
        with TestClient(app) as client:
            response = client.get("/api/xbrl/taxonomies")
            assert {
                "status": response.status_code,
                "text": response.text,
                "content_type": response.headers["content-type"],
            } == _BASELINE["api"]
    finally:
        app.state.database.engine.dispose()
