"""Packaged registry model/CSV fingerprints captured before adapter extraction."""

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from openscope.infrastructure.datasets.factors import (
    available_factor_datasets,
    load_bundled_factors,
    load_factor_dataset,
)
from openscope.infrastructure.files.factors import write_factor_csv
from openscope.shared.errors import FactorError


@pytest.fixture(scope="module")
def baseline() -> dict[str, Any]:
    path = Path(__file__).parents[2] / "contracts/fixtures/registry-before.json"
    value: object = json.loads(path.read_text())
    assert isinstance(value, dict)
    return value


@pytest.mark.parametrize(
    "name",
    ["desnz-2024", "desnz-2025", "desnz-2026", "eea-electricity", "sample", "useeio-1.3", "desnz"],
)
def test_every_packaged_dataset_retains_models_order_and_export_bytes(
    name: str,
    baseline: dict[str, Any],
    tmp_path: Path,
) -> None:
    registry = load_factor_dataset(name)
    expected = baseline["datasets"][name]
    assert len(registry) == expected["rows"]
    payload = json.dumps(
        [factor.model_dump(mode="json") for factor in registry],
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    assert hashlib.sha256(payload).hexdigest() == expected["ordered_models_sha256"]
    output = tmp_path / "factors.csv"
    write_factor_csv(registry, output, header_comment="baseline\nroundtrip")
    assert hashlib.sha256(output.read_bytes()).hexdigest() == expected["csv_sha256"]


def test_catalog_names_are_explicit_case_insensitive_and_not_inferred(
    baseline: dict[str, Any],
) -> None:
    names = available_factor_datasets()
    assert names == baseline["available"]
    names.clear()
    assert available_factor_datasets() == baseline["available"]
    assert list(load_factor_dataset("SAMPLE")) == list(load_bundled_factors())
    with pytest.raises(FactorError, match="Unknown dataset 'unknown'"):
        load_factor_dataset("unknown")
    with pytest.raises(FactorError, match="Unknown dataset 'desnz-2027'"):
        load_factor_dataset("desnz-2027")
