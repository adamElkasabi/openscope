from __future__ import annotations

from openscope.planning.domain.models import Lever, LeverSelector, Scenario


def _scenario(**kw: object) -> Scenario:
    levers = [
        Lever(id="hp", name="Heat pumps", selector=LeverSelector(text="gas"), reduction=1.0,
              start_year=2026),
        Lever(id="travel", name="Travel policy", selector=LeverSelector(scopes=[3]),
              reduction=0.2, start_year=2026),
    ]  # fmt: skip
    data: dict[str, object] = {"name": "Test", "base_year": 2025, "target_year": 2035,
                               "levers": levers, "simulations": 50} | kw  # fmt: skip
    return Scenario.model_validate(data)
