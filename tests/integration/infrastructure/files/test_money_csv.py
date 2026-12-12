"""Money CSV adapter integration tests, including the historical loader regression."""

from pathlib import Path

import pytest

from openscope.infrastructure.files.money import load_fx_csv, load_price_index_csv
from openscope.shared.money import SpendNormaliser


def test_csv_loaders(tmp_path: Path) -> None:
    fx = tmp_path / "fx.csv"
    fx.write_text("year,from,to,rate\n2025,EUR,USD,1.1\n")
    pi = tmp_path / "pi.csv"
    pi.write_text("currency,year,index\nUSD,2022,100\nUSD,2025,110\n")
    n = SpendNormaliser(load_fx_csv(fx), load_price_index_csv(pi))
    qty, _ = n.normalise(1000, "EUR", 2025, "USD", 2022)
    assert qty == pytest.approx(1000.0)


@pytest.mark.parametrize("kind", ["fx", "prices"])
def test_csv_case_normalization_source_and_last_duplicate(tmp_path: Path, kind: str) -> None:
    path = tmp_path / "source-ä.csv"
    if kind == "fx":
        path.write_text("year,from,to,rate\n2025,eur,usd,1.1\n2025,EUR,USD,1.2\n", encoding="utf-8")
        table = load_fx_csv(str(path))
        assert table.rates == {(2025, "EUR", "USD"): 1.2}
        assert table.source == path.name
    else:
        path.write_text("currency,year,index\nusd,2025,100\nUSD,2025,110\n", encoding="utf-8")
        prices = load_price_index_csv(path)
        assert prices.index == {("USD", 2025): 110}
        assert prices.source == path.name


@pytest.mark.parametrize(
    ("contents", "error", "message"),
    [
        ("year,from,to,rate\n2025,EUR,USD,0\n", ValueError, "FX rate must be positive"),
        ("year,from,to,rate\nwrong,EUR,USD,1.1\n", ValueError, "invalid literal"),
        ("year,from,to\n2025,EUR,USD\n", KeyError, "rate"),
    ],
)
def test_fx_parser_preserves_failures(
    tmp_path: Path, contents: str, error: type[Exception], message: str
) -> None:
    path = tmp_path / "invalid.csv"
    path.write_text(contents, encoding="utf-8")
    with pytest.raises(error, match=message):
        load_fx_csv(path)


@pytest.mark.parametrize(
    ("contents", "error", "message"),
    [
        ("currency,year,index\nUSD,2025,-1\n", ValueError, "Price index must be positive"),
        ("currency,year,index\nUSD,2025,wrong\n", ValueError, "could not convert"),
        ("currency,year\nUSD,2025\n", KeyError, "index"),
    ],
)
def test_index_parser_preserves_failures(
    tmp_path: Path, contents: str, error: type[Exception], message: str
) -> None:
    path = tmp_path / "invalid.csv"
    path.write_text(contents, encoding="utf-8")
    with pytest.raises(error, match=message):
        load_price_index_csv(path)


def test_missing_files_and_empty_csv_keep_existing_behavior(tmp_path: Path) -> None:
    missing = tmp_path / "missing.csv"
    with pytest.raises(FileNotFoundError):
        load_fx_csv(missing)
    with pytest.raises(FileNotFoundError):
        load_price_index_csv(missing)
    empty = tmp_path / "empty.csv"
    empty.write_text("", encoding="utf-8")
    assert load_fx_csv(empty).rates == {}
    assert load_price_index_csv(empty).index == {}
