"""Read user-supplied annual rates and price indices without changing their policy.

These adapters preserve the historical CSV encoding, column names, source filename,
row ordering, duplicate last-write behavior and validation exceptions. No rates or
indices are bundled, inferred or fetched from the network.
"""

import csv
from pathlib import Path

from openscope.shared.money import FXTable, PriceIndex

__all__ = ["load_fx_csv", "load_price_index_csv"]


def load_fx_csv(path: str | Path, *, into: FXTable | None = None) -> FXTable:
    """Read annual FX rates from UTF-8 CSV columns year, from, to and rate.

    Args:
        path: Input CSV path. The filename labels newly constructed tables.
        into: Optional existing table for legacy subclass construction. Its source
            label and overridden add behavior are retained.

    Returns:
        A rate table with one destination-currency amount per source-currency unit.

    Raises:
        OSError: If the file cannot be read.
        KeyError: If a required row field is missing.
        ValueError: If numeric fields are malformed or the rate is nonpositive.
    """
    table = FXTable(source=Path(path).name) if into is None else into
    with Path(path).open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            table.add(int(row["year"]), row["from"], row["to"], float(row["rate"]))
    return table


def load_price_index_csv(path: str | Path, *, into: PriceIndex | None = None) -> PriceIndex:
    """Read annual price indices from UTF-8 CSV columns currency, year and index.

    Args:
        path: Input CSV path. The filename labels newly constructed tables.
        into: Optional existing table for legacy subclass construction. Its source
            label and overridden add behavior are retained.

    Returns:
        A currency-specific annual price-index table.

    Raises:
        OSError: If the file cannot be read.
        KeyError: If a required row field is missing.
        ValueError: If numeric fields are malformed or an index is nonpositive.
    """
    pi = PriceIndex(source=Path(path).name) if into is None else into
    with Path(path).open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            pi.add(row["currency"], int(row["year"]), float(row["index"]))
    return pi
