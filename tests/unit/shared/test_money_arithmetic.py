"""Pure spend arithmetic and source-labelled trace regressions."""

import pytest

from openscope.shared.money import FXTable, PriceIndex, SpendNormalisationError, SpendNormaliser

# Round illustrative values, not authoritative FX or price-index data.
FX = FXTable({(2025, "EUR", "USD"): 1.10})
PRICES = PriceIndex({("USD", 2022): 100.0, ("USD", 2025): 110.0})


def test_fx_inverse_and_identity() -> None:
    assert FX.rate(2025, "USD", "EUR") == pytest.approx(1 / 1.10)
    assert FX.rate(2025, "GBP", "gbp") == 1.0
    with pytest.raises(SpendNormalisationError):
        FX.rate(2024, "EUR", "USD")


def test_normalise_converts_then_deflates() -> None:
    qty, trace = SpendNormaliser(FX, PRICES).normalise(1000, "EUR", 2025, "USD", 2022)
    assert qty == pytest.approx(1000 * 1.10 * 100 / 110)
    assert len(trace) == 2


def test_trace_preserves_operation_order_and_source_labels() -> None:
    normaliser = SpendNormaliser(
        FXTable({(2025, "EUR", "USD"): 1.1}, source="rates.csv"),
        PriceIndex({("USD", 2022): 100, ("USD", 2025): 110}, source="prices.csv"),
    )
    amount, trace = normaliser.normalise(1000, "EUR", 2025, "USD", 2022)
    assert amount == pytest.approx(1000)
    assert trace == [
        "FX: 1,000.00 EUR × 1.1 (2025 avg, rates.csv) = 1,100.00 USD",
        "Price year: 1,100.00 USD (2025) × 0.909091 (prices.csv) = 1,000.00 USD (2022 prices)",
    ]


@pytest.mark.parametrize("value", [0, -1])
def test_nonpositive_table_entries_keep_validation(value: float) -> None:
    with pytest.raises(ValueError, match="FX rate must be positive"):
        FXTable().add(2025, "EUR", "USD", value)
    with pytest.raises(ValueError, match="Price index must be positive"):
        PriceIndex().add("USD", 2025, value)


def test_direct_rates_precede_inverse_without_cross_year_or_triangulation() -> None:
    table = FXTable()
    table.add(2025, "eur", "usd", 1.1)
    table.add(2025, "usd", "eur", 0.8)
    assert table.rate(2025, "EUR", "USD") == 1.1
    assert table.rate(2025, "usd", "eur") == 0.8
    with pytest.raises(SpendNormalisationError, match="No 2024 exchange rate"):
        table.rate(2024, "EUR", "USD")
    table.add(2025, "USD", "GBP", 0.7)
    with pytest.raises(SpendNormalisationError, match="between EUR and GBP"):
        table.rate(2025, "EUR", "GBP")


def test_index_direction_same_year_and_missing_data() -> None:
    prices = PriceIndex()
    prices.add("usd", 2022, 100)
    prices.add("USD", 2025, 110)
    assert prices.ratio("usd", 2022, 2025) == 1.1
    assert prices.ratio("USD", 2025, 2022) == pytest.approx(100 / 110)
    assert prices.ratio("EUR", 2025, 2025) == 1.0
    with pytest.raises(SpendNormalisationError, match="No EUR price index for 2022 and/or 2025"):
        prices.ratio("EUR", 2022, 2025)


def test_defaults_are_independent_and_same_currency_same_year_needs_no_tables() -> None:
    first, second = SpendNormaliser(), SpendNormaliser()
    first.fx.add(2025, "EUR", "USD", 1.1)
    first.prices.add("USD", 2025, 110)
    assert second.fx.rates == {} and second.prices.index == {}
    assert second.normalise(12.3456789, "USD", 2025, "USD", 2025) == (12.3456789, [])
    assert not hasattr(FXTable, "from_csv") and not hasattr(PriceIndex, "from_csv")
