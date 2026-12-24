from __future__ import annotations

from openscope.planning.domain import target_models as targets__target_models
from openscope.planning.domain import targets as targets__targets
from openscope.planning.domain.pathways import run
from tests.support.builders.targets.inventory import _inventory
from tests.support.builders.targets.scenario import _scenario


def _build(**kw: object) -> targets__target_models.TargetDisclosure:
    inv, sc = _inventory(), _scenario(**kw)
    return targets__targets.build(inv, sc, run(inv, sc), reporting_year=2025)
