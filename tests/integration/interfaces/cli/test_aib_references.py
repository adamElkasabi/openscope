from __future__ import annotations

from pathlib import Path

import pytest

from openscope.factors import FactorRegistry
from openscope.interfaces.cli.main import main
from tests.support.builders.aib.constants import CO2, PRODUCTION, RESIDUAL


def test_cli_import_aib(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    openpyxl = pytest.importorskip("openpyxl")
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for name, rows in (("CO2", CO2), ("Residual Mixes", RESIDUAL), ("Production Mix", PRODUCTION)):
        ws = wb.create_sheet(name)
        for row in rows:
            ws.append(list(row))
    src = tmp_path / "2025_Final_Residual_mix_results.xlsx"
    wb.save(src)
    out = tmp_path / "aib.csv"
    assert main(["import-aib", str(src), "--out", str(out)]) == 0
    printed = capsys.readouterr().out
    assert "Wrote 5 factors" in printed and "no residual mix published:      AT" in printed
    assert "Copyright AIB" in out.read_text()
    assert "AIB-2025-RM-DE" in FactorRegistry.from_csv(out)
