"""Historical money APIs stay outside the pure kernel and remain interoperable."""

import pickle
from pathlib import Path

from openscope.infrastructure.files.money import load_fx_csv, load_price_index_csv
from openscope.interfaces.library import money as legacy__money
from openscope.shared import money


def test_legacy_csv_and_normalizer_defaults_remain_usable(tmp_path: Path) -> None:
    fx = tmp_path / "fx.csv"
    fx.write_text("year,from,to,rate\n2025,EUR,USD,1.1\n", encoding="utf-8")
    pi = tmp_path / "pi.csv"
    pi.write_text("currency,year,index\nUSD,2022,100\nUSD,2025,110\n", encoding="utf-8")
    old = legacy__money.SpendNormaliser(
        legacy__money.FXTable.from_csv(fx), legacy__money.PriceIndex.from_csv(pi)
    )
    new = money.SpendNormaliser(load_fx_csv(fx), load_price_index_csv(pi))
    assert old.normalise(1000, "EUR", 2025, "USD", 2022) == new.normalise(
        1000, "EUR", 2025, "USD", 2022
    )
    default = legacy__money.SpendNormaliser()
    assert isinstance(default.fx, legacy__money.FXTable)
    assert isinstance(default.prices, legacy__money.PriceIndex)
    assert isinstance(default, money.SpendNormaliser)
    assert isinstance(old.fx, money.FXTable) and isinstance(old.prices, money.PriceIndex)
    assert legacy__money.SpendNormalisationError is money.SpendNormalisationError
    assert default.fx.from_csv(fx) == old.fx
    assert default.prices.from_csv(pi) == old.prices
    restored = pickle.loads(pickle.dumps(old))
    assert type(restored) is legacy__money.SpendNormaliser
    assert restored == old
    assert pickle.loads(b"copenscope.interfaces.library.money\nFXTable\n.") is legacy__money.FXTable
    assert (
        pickle.loads(b"copenscope.interfaces.library.money\nPriceIndex\n.")
        is legacy__money.PriceIndex
    )


class DoubledFX(legacy__money.FXTable):
    """Test consumer overriding the historical builder extension point."""

    def add(self, year: int, from_ccy: str, to_ccy: str, rate: float) -> None:
        super().add(year, from_ccy, to_ccy, rate * 2)


class DoubledIndex(legacy__money.PriceIndex):
    """Test consumer overriding the historical index builder extension point."""

    def add(self, currency: str, year: int, value: float) -> None:
        super().add(currency, year, value * 2)


def test_legacy_csv_keeps_subclass_construction_and_add_overrides(tmp_path: Path) -> None:
    fx = tmp_path / "fx.csv"
    fx.write_text("year,from,to,rate\n2025,EUR,USD,1.1\n", encoding="utf-8")
    pi = tmp_path / "pi.csv"
    pi.write_text("currency,year,index\nUSD,2025,110\n", encoding="utf-8")
    table = DoubledFX.from_csv(fx)
    prices = DoubledIndex.from_csv(pi)
    assert type(table) is DoubledFX and table.rate(2025, "EUR", "USD") == 2.2
    assert type(prices) is DoubledIndex and prices.index == {("USD", 2025): 220}
    assert table.source == fx.name and prices.source == pi.name
