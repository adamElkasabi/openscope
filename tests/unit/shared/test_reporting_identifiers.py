"""Pure reporting identifiers retain their serialized values and standard labels."""

import pytest

from openscope.shared.reporting import (
    CalculationMethod,
    EnergySource,
    Scope,
    Scope2Method,
    Scope3Category,
)


def test_reporting_identifiers_are_not_inferred_from_year_or_transport() -> None:
    assert [item.value for item in Scope] == [1, 2, 3]
    assert [item.value for item in Scope3Category] == list(range(1, 16))
    assert Scope3Category.PURCHASED_GOODS_AND_SERVICES.label == "Purchased goods and services"
    assert Scope3Category.INVESTMENTS.label == "Investments"
    assert len({item.label for item in Scope3Category}) == 15
    assert Scope2Method("location_based") is Scope2Method.LOCATION_BASED
    assert CalculationMethod("spend_based") is CalculationMethod.SPEND_BASED
    assert EnergySource("heat") is EnergySource.HEAT
    with pytest.raises(ValueError):
        Scope(4)
    with pytest.raises(ValueError):
        Scope3Category(16)
