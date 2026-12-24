from openscope import (
    EmissionFactor,
)
from openscope.shared.money import FXTable, PriceIndex

FX = FXTable({(2025, "EUR", "USD"): 1.10})
PRICES = PriceIndex({("USD", 2022): 100.0, ("USD", 2025): 110.0})
FACTOR = EmissionFactor(
    factor_id="SPEND-USD-2022",
    name="Test spend factor",
    activity_unit="USD",
    co2e_kg=0.5,
    year=2022,
    source="test",
)
