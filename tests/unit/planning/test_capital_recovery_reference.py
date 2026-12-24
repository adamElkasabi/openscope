import pytest

from openscope.planning.domain.pathways import capital_recovery_factor


def test_capital_recovery_factor() -> None:
    assert capital_recovery_factor(0, 10) == pytest.approx(0.1)
    assert capital_recovery_factor(0.08, 20) == pytest.approx(0.101852, rel=1e-5)
