from __future__ import annotations

from openscope.infrastructure.files.factor_importers import aib
from tests.support.builders.aib.constants import CO2, PRODUCTION, RESIDUAL


def _report() -> aib.ImportReport:
    return aib.parse(CO2, RESIDUAL, PRODUCTION, 2025)
