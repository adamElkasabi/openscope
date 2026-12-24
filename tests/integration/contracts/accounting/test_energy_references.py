import pytest

from openscope import (
    ActivityRecord,
    Calculator,
    FactorRegistry,
    Inventory,
    Scope,
)
from openscope.accounting.domain.energy import GridMix, biogenic_t, energy_mix
from openscope.infrastructure.files.activities import read_activities
from openscope.reporting.application.build_disclosure import build
from openscope.reporting.domain.models import Period
from tests.support.builders.energy.constants import EX
from tests.support.builders.energy.desnz2025 import desnz2025 as desnz2025
from tests.support.builders.energy.mixed_inventory import _mixed_inventory


def test_engine_traces_energy_and_biogenic(desnz2025: FactorRegistry) -> None:
    r = Calculator(desnz2025).calculate(
        ActivityRecord(
            activity_id="d",
            quantity=1000,
            unit="L",
            scope=Scope.SCOPE_1,
            factor_id="DESNZ-2025-1_101_1011_8",
        )  # fmt: skip
    )
    assert r.energy_kwh == pytest.approx(9906, abs=10)
    assert r.biogenic_co2_kg == pytest.approx(140)
    assert any(t.startswith("Energy:") for t in r.trace)
    assert any("outside the scopes" in t for t in r.trace)


def test_energy_mix_counts_electricity_once_and_caps_certificates() -> None:
    m = energy_mix(_mixed_inventory())
    assert m.electricity_total == pytest.approx(1500)  # MWh, location-based rows only
    assert m.electricity_renewable_certificates == pytest.approx(1000)  # capped at HQ use
    assert m.electricity_other == pytest.approx(500)
    assert m.fossil_fuels == pytest.approx(2000)
    assert m.total == pytest.approx(3500)
    assert m.fossil is None and m.undetermined == pytest.approx(500)

    g = energy_mix(_mixed_inventory(), GridMix(0.5, 0.2, 0.3))
    assert g.fossil == pytest.approx(2000 + 250)
    assert g.nuclear == pytest.approx(100)
    assert g.renewable == pytest.approx(1000 + 150)
    assert g.undetermined == 0


def test_biogenic_scope2_uses_location_based_rows() -> None:
    assert biogenic_t(_mixed_inventory(), Scope.SCOPE_2) == pytest.approx(150)  # 1.5 GWh x 0.1 kg


def test_grid_mix_validation() -> None:
    with pytest.raises(ValueError, match="sum to 100"):
        GridMix(0.5, 0.5, 0.5)


def test_esrs_disclosure_has_energy_section_and_biogenic_rows() -> None:
    d = build(Period(_mixed_inventory(), 2025, "AR6"), net_revenue=10_000_000)
    rows = {r.key: r for r in d.rows}
    assert rows["energy_total"].section == "E1-5"
    assert rows["energy_total"].current == pytest.approx(3500)
    assert rows["energy_fossil"].current is None  # undetermined without a grid mix
    assert rows["energy_fossil_fuels"].current == pytest.approx(2000)
    assert rows["energy_renewable_share"].current is None
    assert rows["energy_renewable"].current is None
    assert rows["energy_renewable_purchased"].current is None
    assert rows["energy_intensity"].current == pytest.approx(350)
    assert rows["biogenic"].current == pytest.approx(150)
    assert {c.code for c in d.checks} >= {"energy-mix", "biogenic-co2", "self-generated-renewables"}

    with_mix = build(Period(_mixed_inventory(), 2025, "AR6"), grid_mix=GridMix(0.5, 0.2, 0.3))
    assert "energy-mix" not in {c.code for c in with_mix.checks}
    assert {r.key: r for r in with_mix.rows}["energy_fossil"].current == pytest.approx(2250)


def test_issb_has_no_energy_section() -> None:
    d = build(Period(_mixed_inventory(), 2025, "AR6"), framework="issb")
    assert {r.section for r in d.rows} == {"S2"}


def test_demo_inventory_energy(desnz2025: FactorRegistry) -> None:
    reg = FactorRegistry.bundled().merge(desnz2025)
    acts = read_activities(EX / "uk_demo_activities.csv")
    inv = Inventory(Calculator(reg).calculate_many(acts).results)
    m = energy_mix(inv)
    assert m.fossil_fuels == pytest.approx(1183.3, abs=0.5)  # gas 767 + diesel 416 MWh
    assert m.electricity_renewable_certificates == pytest.approx(600)
    assert m.lines_without_energy == 0  # the refrigerant line is non-energy
