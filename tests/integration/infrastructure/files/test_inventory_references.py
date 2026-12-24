from pathlib import Path

import pytest

from openscope import FactorRegistry, Inventory
from openscope.infrastructure.files.results import write_results
from openscope.shared.errors import FactorError
from tests.support.builders.inventory_and_io.inventory import inventory as inventory


def test_write_results_roundtrip(tmp_path: Path, inventory: Inventory) -> None:
    out = tmp_path / "results.csv"
    write_results(inventory.results, out)
    lines = out.read_text().splitlines()
    assert len(lines) == len(inventory.results) + 1
    assert lines[0].startswith("activity_id,scope")


def test_registry_rejects_duplicates_and_merge_overrides(tmp_path: Path) -> None:
    csv = tmp_path / "f.csv"
    csv.write_text(
        "factor_id,name,activity_unit,co2e_kg,source\n"
        "DEMO-HOTEL-NIGHT,Hotel (custom),night,15,My study\n"
    )
    merged = FactorRegistry.bundled().merge(FactorRegistry.from_csv(csv))
    assert merged.get("DEMO-HOTEL-NIGHT").co2e_kg == 15

    reg = FactorRegistry.from_csv(csv)
    with pytest.raises(FactorError, match="Duplicate"):
        reg.add(reg.get("DEMO-HOTEL-NIGHT"))


def test_bad_factor_row_reports_line(tmp_path: Path) -> None:
    csv = tmp_path / "bad.csv"
    csv.write_text("factor_id,name,activity_unit,co2e_kg,source\nX,Bad,kWh,abc,src\n")
    with pytest.raises(FactorError, match=":2:"):
        FactorRegistry.from_csv(csv)
