from __future__ import annotations

import json
from pathlib import Path

import pytest

from openscope.factors import FactorRegistry
from openscope.interfaces.cli.main import main
from tests.support.builders.eea.constants import FIGURE


def test_cli_import(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    src = tmp_path / "fig2.json"
    src.write_text(json.dumps(FIGURE), encoding="utf-8")
    out = tmp_path / "eea.csv"
    assert main(["import-eea", str(src), "--out", str(out), "--first-year", "2024"]) == 0
    printed = capsys.readouterr().out
    assert "Wrote 5 factors" in printed and "early estimate:           2025" in printed
    assert "European Environment Agency" in out.read_text(encoding="utf-8")
    assert "EEA-2024-DE" in FactorRegistry.from_csv(out)
