import pytest

from openscope import (
    FactorRegistry,
)
from openscope.infrastructure.files.factor_importers import desnz
from openscope.shared.reporting import EnergySource
from tests.support.builders.energy.desnz2025 import desnz2025 as desnz2025


def test_desnz_derived_net_calorific_values(desnz2025: FactorRegistry) -> None:
    diesel = desnz2025.get("DESNZ-2025-1_101_1011_8")  # diesel (average biofuel blend), litres
    assert diesel.energy_source == EnergySource.FOSSIL_FUEL
    assert diesel.energy_kwh_per_unit == pytest.approx(9.906, abs=0.01)
    gas_gross = desnz2025.get("DESNZ-2025-1_100_1004_6")  # natural gas, kWh gross CV
    assert gas_gross.energy_kwh_per_unit == pytest.approx(0.9026, abs=0.001)  # net / gross
    biodiesel = desnz2025.get("DESNZ-2025-2_103_1032_8")  # via the GJ factor
    assert biodiesel.energy_source == EnergySource.RENEWABLE_FUEL
    assert biodiesel.energy_kwh_per_unit == pytest.approx(9.2, abs=0.05)


def test_desnz_biogenic_links(desnz2025: FactorRegistry) -> None:
    assert desnz2025.get("DESNZ-2025-1_101_1011_8").biogenic_co2_kg == pytest.approx(0.14)
    grid = desnz2025.get("DESNZ-2025-7_400_4000_5")
    assert grid.energy_source == EnergySource.ELECTRICITY and grid.energy_kwh_per_unit == 1
    assert grid.biogenic_co2_kg == pytest.approx(0.11507)
    refrigerant = desnz2025.get("DESNZ-2025-3_201_2156_3")
    assert refrigerant.energy_source == EnergySource.NON_ENERGY


def test_ambiguous_biogenic_match_is_not_linked() -> None:
    header = ("ID", "Scope", "Level 1", "Level 2", "Level 3", "Level 4", "Column Text", "UOM",
              "GHG/Unit", "GHG Conversion Factor 2025")  # fmt: skip
    rows = [
        header,
        ("1_1_1_8_1", "Scope 1", "Fuels", "Liquid fuels", "X", None, None, "litres", "kg CO2e", 2),
        ("1_2_1_8_1", "Scope 1", "Fuels", "Other liquid", "X", None, None, "litres", "kg CO2e", 3),
        ("99_1_1_8_2", "Outside of Scopes", "Outside of scopes", "Y", "X", None, None, "litres",
         "kg CO2e of CO2 per unit", 0.5),
    ]  # fmt: skip
    rep = desnz.parse_rows(rows, 2025)
    assert rep.biogenic_linked == 0
