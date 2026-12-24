"""Historical registry entry points and genuine pre-move pickle compatibility."""

import json
import pickle
from pathlib import Path
from typing import Any

import pytest

import openscope
from openscope.factors import FactorRegistry as LegacyRegistry
from openscope.factors.domain.edition import generic_id
from openscope.factors.domain.models import EmissionFactor
from openscope.factors.domain.registry import FactorRegistry
from openscope.infrastructure.files.factors import CSV_COLUMNS as adapter_columns
from openscope.interfaces.library.registry import CSV_COLUMNS
from openscope.interfaces.library.registry import generic_id as legacy_generic_id
from tests.support.contracts.compatibility import historical_pickle_boundary


@pytest.fixture(scope="module")
def baseline() -> dict[str, Any]:
    value: object = json.loads(
        (Path(__file__).parent / "fixtures/registry-before.json").read_text()
    )
    assert isinstance(value, dict)
    return value


def test_legacy_paths_pickle_and_edition_notes_remain_supported(baseline: dict[str, Any]) -> None:
    assert openscope.FactorRegistry is LegacyRegistry
    assert legacy_generic_id is generic_id and CSV_COLUMNS is adapter_columns
    registry = historical_pickle_boundary(baseline["legacy_pickle"])
    if registry is None:
        return
    assert type(registry) is LegacyRegistry and isinstance(registry, FactorRegistry)
    for text, expected in baseline["resolutions"].items():
        year = None if text == "None" else int(text)
        factor, note = registry.resolve("TEST-A", year)
        assert [factor.factor_id, note] == expected
    assert type(registry.merge(LegacyRegistry())) is LegacyRegistry
    assert pickle.loads(pickle.dumps(registry)).editions("TEST-A") == [2024, 2025, 2026]


def test_legacy_load_export_factories_remain_loading_capable(tmp_path: Path) -> None:
    sample = LegacyRegistry.bundled()
    path = tmp_path / "f.csv"
    sample.to_csv(path, "test comment")
    loaded = LegacyRegistry.from_csv(path)
    assert type(loaded) is LegacyRegistry
    assert list(loaded) == list(sample)
    assert type(LegacyRegistry.dataset("sample")) is LegacyRegistry
    assert "sample" in LegacyRegistry.available_datasets()


class MarkedRegistry(LegacyRegistry):
    """Existing consumer subclass with a builder extension point."""

    def add(self, factor: EmissionFactor, *, override: bool = False) -> None:
        super().add(factor.model_copy(update={"notes": "custom builder"}), override=override)


def test_csv_factory_retains_requested_subclass_and_builder_hooks(tmp_path: Path) -> None:
    path = tmp_path / "f.csv"
    path.write_text("factor_id,name,activity_unit,co2e_kg,source\nX,Test,kWh,1,src\n")
    registry = MarkedRegistry.from_csv(path)
    assert type(registry) is MarkedRegistry
    assert registry.get("X").notes == "custom builder"
