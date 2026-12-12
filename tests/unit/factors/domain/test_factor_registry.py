"""Pure registry behavior without loading, writing or persistence abstractions."""

import pytest

from openscope.accounting.domain.ports import FactorReader
from openscope.factors.domain.models import EmissionFactor
from openscope.factors.domain.registry import FactorRegistry
from openscope.shared.errors import FactorError
from openscope.shared.reporting import Scope, Scope3Category


def factor(identifier: str, value: float = 1, **updates: object) -> EmissionFactor:
    return EmissionFactor.model_validate(
        {
            "factor_id": identifier,
            "name": "Grid electricity",
            "activity_unit": "kWh",
            "co2e_kg": value,
            "source": "test-source",
            "scope": 2,
            "region": "GB",
        }
        | updates
    )


def test_registry_is_direct_ordered_lookup_not_a_loader() -> None:
    first, second = factor("X-2025-A"), factor("X-2024-A", 2)
    registry = FactorRegistry([first, second])
    reader: FactorReader = registry
    assert reader.get(first.factor_id) is first
    assert len(registry) == 2 and list(registry) == [first, second]
    assert "X-2025-A" in reader and "X-A" not in reader
    assert registry.editions("X-A") == [2024, 2025]
    assert not any(hasattr(registry, name) for name in ["from_csv", "dataset", "bundled", "to_csv"])
    with pytest.raises(FactorError, match="Unknown factor_id 'missing'"):
        reader.get("missing")


def test_duplicate_override_merge_preserve_inputs_order_and_identity() -> None:
    original, replacement, extra = factor("X-2025-A"), factor("X-2025-A", 5), factor("B")
    left, right = FactorRegistry([original]), FactorRegistry([replacement, extra])
    with pytest.raises(FactorError, match="Duplicate factor_id 'X-2025-A'"):
        left.add(replacement)
    merged = left.merge(right)
    assert type(merged) is FactorRegistry
    assert list(merged) == [replacement, extra] and merged.get("X-2025-A") is replacement
    assert left.get("X-2025-A") is original and list(right) == [replacement, extra]
    left.add(replacement, override=True)
    assert len(left) == 1 and left.get("X-2025-A") is replacement
    assert left.editions("X-A") == [2025]


def test_search_retains_case_insensitive_filters_and_insertion_order() -> None:
    a, b, c = factor("A"), factor("B", region="DE"), factor("C", scope=3, scope3_category=1)
    registry = FactorRegistry([a, b, c])
    assert registry.search(text="GRID") == [a, b, c]
    assert registry.search(region="gb", scope=Scope.SCOPE_2) == [a]
    assert registry.search(scope3_category=Scope3Category.PURCHASED_GOODS_AND_SERVICES) == [c]
    assert registry.search(text="missing") == []


def test_empty_registry_and_non_yearly_ids_are_not_invented_editions() -> None:
    registry = FactorRegistry([factor("USEEIO-1.3-A"), factor("PLAIN")])
    assert registry.editions("USEEIO-A") == []
    assert registry.resolve("USEEIO-1.3-A", 2025) == (registry.get("USEEIO-1.3-A"), None)
    with pytest.raises(FactorError, match="Unknown factor_id 'USEEIO-A'"):
        registry.resolve("USEEIO-A", 2025)
    assert list(FactorRegistry()) == []
