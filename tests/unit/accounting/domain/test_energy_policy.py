"""Independent energy arithmetic and null-not-zero coverage expectations."""

import builtins
from importlib import resources
from typing import NoReturn

import pytest

from openscope.accounting.domain.energy import GridMix, biogenic_t, energy_mix
from openscope.accounting.domain.inventory import Inventory
from openscope.accounting.domain.models import EmissionResult
from openscope.shared.reporting import Scope


def _row(identifier: str, mwh: float | None, source: str, **updates: object) -> EmissionResult:
    fields: dict[str, object] = {
        "activity_id": identifier,
        "scope": 2,
        "scope3_category": None,
        "scope2_method": "location_based",
        "method": "average_data",
        "site": "A",
        "factor_id": "F",
        "factor_source": "test",
        "factor_status": "reference",
        "gwp_set": "AR6",
        "quantity": 1,
        "unit": "kWh",
        "converted_quantity": 1,
        "factor_unit": "kWh",
        "gas_kg": {},
        "co2e_kg": 1,
        "data_quality_score": 2,
        "trace": [],
        "energy_kwh": None if mwh is None else mwh * 1000,
        "energy_source": source,
        "biogenic_co2_kg": 100,
    }
    return EmissionResult.model_validate(fields | updates)


def test_physical_energy_and_certificate_cap_are_independent_of_heat() -> None:
    inventory = Inventory(
        [
            _row("electricity-lb", 100, "electricity"),
            _row("certificate", 150, "renewable_electricity", scope2_method="market_based"),
            _row("heat-mb-only", 40, "heat", scope2_method="market_based"),
            _row("fuel", 20, "fossil_fuel", scope=1, scope2_method=None),
        ]
    )
    mix = energy_mix(inventory)
    assert mix.total == 160
    assert mix.electricity_total == mix.electricity_renewable_certificates == 100
    assert mix.heat == 40
    assert mix.undetermined == 40
    assert mix.renewable_known == 100
    assert mix.renewable is mix.fossil is mix.nuclear is None
    assert biogenic_t(inventory, Scope.SCOPE_2) == 0.1  # excludes both MB-only rows


def test_mix_precedence_and_partial_coverage_withhold_source_totals() -> None:
    inventory = Inventory(
        [
            _row("lb", 100, "electricity", supply_mix=(0.4, 0.2, 0.4)),
            _row(
                "mb-known",
                30,
                "electricity",
                scope2_method="market_based",
                supply_mix=(0.6, 0.1, 0.3),
            ),
            _row("mb-unknown", 70, "electricity", scope2_method="market_based"),
        ]
    )
    mix = energy_mix(inventory, GridMix(0.2, 0.3, 0.5))
    assert mix.electricity_fossil == pytest.approx(30 * 0.6 + 70 * 0.2)
    assert mix.electricity_nuclear == pytest.approx(30 * 0.1 + 70 * 0.3)
    assert mix.renewable == pytest.approx(30 * 0.3 + 70 * 0.5)
    assert mix.electricity_undetermined == 0
    assert list(mix.mix_basis.values()) == [30, 70]
    incomplete = energy_mix(
        Inventory(
            [
                _row("known", 50, "electricity", supply_mix=(0.4, 0.2, 0.4)),
                _row("unknown", 50, "electricity"),
            ]
        )
    )
    assert incomplete.electricity_undetermined == 50
    assert incomplete.renewable_known == 20
    assert incomplete.renewable is incomplete.fossil is incomplete.nuclear is None


def test_direct_energy_aggregation_needs_no_files_or_resources() -> None:
    inventory = Inventory([_row("lb", 100, "electricity")])

    def forbidden(*args: object, **kwargs: object) -> NoReturn:
        raise AssertionError("energy attempted I/O")

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(builtins, "open", forbidden)
        patch.setattr(resources, "files", forbidden)
        mix = energy_mix(inventory, GridMix(0.6, 0.1, 0.3))
        assert mix.total == 100
        assert mix.fossil == 60
        assert mix.nuclear == 10
        assert mix.renewable == 30
