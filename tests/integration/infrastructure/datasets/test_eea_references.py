from __future__ import annotations

import pytest

from openscope.factors import FactorRegistry


def test_bundled_dataset() -> None:
    reg = FactorRegistry.dataset("eea-electricity")
    assert len(reg) == 308  # 27 countries + EU-27, 2015-2025
    assert reg.editions("EEA-DE") == list(range(2015, 2026))
    g = {c: reg.get(f"EEA-2024-{c}").co2e_kg for c in ("SE", "FR", "EU27", "DE", "PL")}
    assert all(value is not None for value in g.values())
    known = {country: value for country, value in g.items() if value is not None}
    assert known["SE"] < known["FR"] < known["EU27"] < known["DE"] < known["PL"]
    assert g["EU27"] == pytest.approx(0.183)
