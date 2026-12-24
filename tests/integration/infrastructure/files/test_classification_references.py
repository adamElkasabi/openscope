from pathlib import Path

import pytest

from openscope.classify import (
    RuleSet,
    read_ledger,
)
from openscope.shared.errors import OpenScopeError
from tests.support.builders.classify.constants import LEDGER


def test_ledger_aliases_and_normalisation() -> None:
    lines = read_ledger(LEDGER)
    assert len(lines) == 40
    first = lines[0]
    assert first.line_id == "AP-1001"
    assert first.supplier == "Northbeam Consulting Ltd"
    assert first.account_name == "Consulting fees"
    assert first.amount == 18500 and first.currency == "USD"
    assert first.date is not None and first.date.year == 2025


def test_ledger_default_currency_and_generated_ids(tmp_path: Path) -> None:
    p = tmp_path / "l.csv"
    p.write_text('Vendor,Amount\nAcme,"1,200.50"\nBeta,10\n')
    lines = read_ledger(p, default_currency="EUR")
    assert [ln.line_id for ln in lines] == ["L00001", "L00002"]
    assert lines[0].amount == 1200.5 and lines[0].currency == "EUR"


def test_ledger_missing_columns(tmp_path: Path) -> None:
    p = tmp_path / "l.csv"
    p.write_text("Vendor,Memo\nAcme,x\n")
    with pytest.raises(OpenScopeError, match="amount"):
        read_ledger(p)


def test_invalid_rule_reports_line(tmp_path: Path) -> None:
    p = tmp_path / "r.csv"
    p.write_text("rule_id,field,pattern,decision,scope3_category\nR1,supplier,x,classify,\n")
    with pytest.raises(OpenScopeError, match=":2:.*scope3_category"):
        RuleSet.from_csv(p)
