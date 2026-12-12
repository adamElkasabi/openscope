"""Historical money APIs stay outside the pure kernel and remain interoperable."""

import pickle
from pathlib import Path

from openscope import money as legacy
from openscope.infrastructure.files.money import load_fx_csv, load_price_index_csv
from openscope.shared import money


def test_legacy_csv_and_normalizer_defaults_remain_usable(tmp_path: Path) -> None:
    fx = tmp_path / "fx.csv"
    fx.write_text("year,from,to,rate\n2025,EUR,USD,1.1\n", encoding="utf-8")
    pi = tmp_path / "pi.csv"
    pi.write_text("currency,year,index\nUSD,2022,100\nUSD,2025,110\n", encoding="utf-8")
    old = legacy.SpendNormaliser(legacy.FXTable.from_csv(fx), legacy.PriceIndex.from_csv(pi))
    new = money.SpendNormaliser(load_fx_csv(fx), load_price_index_csv(pi))
    assert old.normalise(1000, "EUR", 2025, "USD", 2022) == new.normalise(
        1000, "EUR", 2025, "USD", 2022
    )
    default = legacy.SpendNormaliser()
    assert isinstance(default.fx, legacy.FXTable)
    assert isinstance(default.prices, legacy.PriceIndex)
    assert isinstance(default, money.SpendNormaliser)
    assert isinstance(old.fx, money.FXTable) and isinstance(old.prices, money.PriceIndex)
    assert legacy.SpendNormalisationError is money.SpendNormalisationError
    assert default.fx.from_csv(fx) == old.fx
    assert default.prices.from_csv(pi) == old.prices
    restored = pickle.loads(pickle.dumps(old))
    assert type(restored) is legacy.SpendNormaliser
    assert restored == old
    assert pickle.loads(b"copenscope.money\nFXTable\n.") is legacy.FXTable
    assert pickle.loads(b"copenscope.money\nPriceIndex\n.") is legacy.PriceIndex


class DoubledFX(legacy.FXTable):
    """Test consumer overriding the historical builder extension point."""

    def add(self, year: int, from_ccy: str, to_ccy: str, rate: float) -> None:
        super().add(year, from_ccy, to_ccy, rate * 2)


class DoubledIndex(legacy.PriceIndex):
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
