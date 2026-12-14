"""Independent arithmetic and quality expectations without schema or calculator imports."""

from dataclasses import dataclass

import pytest

from openscope.pcaf.domain.estimation import (
    building_values,
    economic_values,
    physical_values,
    reported_values,
    scope3_values,
    vehicle_values,
)


@dataclass(frozen=True)
class Activity:
    scope: int
    quantity: float
    factor_kgco2e_per_unit: float


@pytest.mark.parametrize("verified,score", [(True, 1), (False, 2)])
def test_reported_emissions_and_original_assurance_score(verified: bool, score: int) -> None:
    assert reported_values(10, 20, verified=verified) == (10, 20, score, False)


@pytest.mark.parametrize(
    "method,specific,score",
    [
        ("physical_energy", False, 2),
        ("physical_production", False, 3),
        ("vehicle_fuel", False, 1),
        ("building_energy", True, 1),
        ("building_energy", False, 2),
    ],
)
def test_physical_scopes_process_boundary_and_scores(
    method: str, specific: bool, score: int
) -> None:
    activities = [Activity(1, 2000, 3), Activity(2, 4000, 5), Activity(1, 500, 2)]
    before = tuple(activities)
    assert physical_values(
        method,
        activities,
        process_scope1=4,
        supplier_specific=specific,
    ) == (11, 20, score, False)
    assert tuple(activities) == before


def test_physical_accumulation_preserves_original_order_and_empty_scope_type() -> None:
    activities = [Activity(1, 1e16, 1000), Activity(1, 1, 1000), Activity(1, 1, 1000)]
    result = physical_values(
        "physical_energy", activities, process_scope1=0, supplier_specific=False
    )
    assert result == (sum([1e16, 1.0, 1.0]), 0, 2, False)
    assert type(result[1]) is int


@pytest.mark.parametrize(
    "method,turnover,expected,score,direct",
    [
        ("economic_revenue", None, 100, 4, False),
        ("economic_assets", None, 100, 5, True),
        ("economic_turnover", 2.5, 250, 5, True),
    ],
)
def test_economic_formulas_preserve_direct_vs_asset_emissions(
    method: str,
    turnover: float | None,
    expected: float,
    score: int,
    direct: bool,
) -> None:
    assert economic_values(
        method,
        1000,
        asset_turnover=turnover,
        scope1_per_unit=0.1,
        scope2_per_unit=0.2,
    ) == (expected, expected * 2, score, direct)


@pytest.mark.parametrize(
    "method,energy,area,scope1,score",
    [
        ("building_energy_label", 20, 100, 0.4, 3),
        ("building_statistical_area", 20, 100, 0.4, 4),
        ("building_average", 20, None, 0.004, 5),
    ],
)
def test_building_statistics_keep_area_and_per_building_units_separate(
    method: str,
    energy: float,
    area: float | None,
    scope1: float,
    score: int,
) -> None:
    assert building_values(
        method,
        energy,
        floor_area_m2=area,
        scope1_kg_per_kwh=0.2,
        scope2_kg_per_kwh=0.5,
    ) == (scope1, energy * (area or 1) * 0.5 / 1000, score, False)


@pytest.mark.parametrize(
    "distance,efficiency,score",
    [
        ("actual", "make_model", 1),
        ("local_statistics", "make_model", 2),
        ("regional_statistics", "make_model", 3),
        ("local_statistics", "vehicle_type", 4),
        ("regional_statistics", "average_vehicle", 5),
    ],
)
def test_hybrid_vehicle_arithmetic_and_all_five_scores(
    distance: str,
    efficiency: str,
    score: int,
) -> None:
    assert vehicle_values(
        10000,
        distance_basis=distance,
        efficiency_basis=efficiency,
        fuel_litres_per_100km=5,
        electricity_kwh_per_100km=10,
        fuel_factor_kgco2e_per_litre=2,
        electricity_factor_kgco2e_per_kwh=0.5,
    ) == (1, 0.5, score, False)


@pytest.mark.parametrize("verified,score", [(True, 1), (False, 2)])
def test_scope3_reported_zero_is_known_and_has_separate_score(verified: bool, score: int) -> None:
    assert scope3_values(
        "reported",
        tco2e=0,
        verified=verified,
        converted_revenue=None,
        tco2e_per_currency=None,
    ) == (0, score)


def test_scope3_revenue_has_its_own_explicit_converted_amount_and_score() -> None:
    assert scope3_values(
        "economic_revenue",
        tco2e=None,
        verified=False,
        converted_revenue=5000,
        tco2e_per_currency=0.2,
    ) == (1000, 4)
