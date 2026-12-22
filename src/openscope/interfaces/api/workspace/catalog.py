"""Catalog feature HTTP projection and adapter composition; no business or SQL policy."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import openscope.shared.units as units__units
from openscope import __version__
from openscope.factors.domain.models import EmissionFactor
from openscope.infrastructure.datasets.classification_rules import load_default_rules
from openscope.infrastructure.datasets.factors import (
    load_bundled_factors,
    load_factor_dataset,
)
from openscope.infrastructure.files.classification_rules import load_rule_csv
from openscope.infrastructure.files.factors import load_factor_csv
from openscope.infrastructure.files.workspace_uploads import _save_upload as _save_upload
from openscope.infrastructure.system.settings import Settings
from openscope.interfaces.api.schemas import factors as factors_schemas
from openscope.interfaces.api.schemas import metadata as metadata_schemas
from openscope.shared.reporting import Scope3Category
from openscope.workspace.application import catalog
from openscope.workspace.application.errors import NotFound as NotFound


def _to_factor_out(f: EmissionFactor) -> factors_schemas.FactorOut:
    return factors_schemas.FactorOut(
        factor_id=f.factor_id,
        name=f.name,
        activity_unit=f.activity_unit,
        co2e_kg=f.co2e_kg,
        gases=f.gases,
        gwp_basis=f.gwp_basis,
        scope=int(f.scope) if f.scope else None,
        scope3_category=int(f.scope3_category) if f.scope3_category else None,
        scope2_method=f.scope2_method.value if f.scope2_method else None,
        region=f.region,
        year=f.year,
        source=f.source,
        source_url=f.source_url,
        status=f.status.value,
        notes=f.notes,
    )


class Catalog:
    """Consumed catalog transport boundary over native application use cases."""

    def __init__(self, settings: Settings, find_demo: Callable[[str], Path | None]) -> None:
        """Load factors and rules once, preserving input order and overrides."""
        self._demo_file = find_demo
        self.settings = settings
        reg = load_bundled_factors()
        for name in settings.datasets:
            reg = reg.merge(load_factor_dataset(name))
        for path in settings.factor_files:
            reg = reg.merge(load_factor_csv(path))
        self.registry = reg
        self.rules = load_default_rules()
        for path in settings.rule_files:
            self.rules = self.rules + load_rule_csv(path)
        self.spend_factors = [
            f
            for f in reg
            if units__units.get_unit(f.activity_unit).dimension.startswith("currency:")
        ]
        self._factor_list = sorted(reg, key=lambda f: f.factor_id)

    def meta(self) -> metadata_schemas.Meta:
        """Retain the existing meta transport/composition boundary."""
        return metadata_schemas.Meta(
            version=__version__,
            datasets=["sample", *self.settings.datasets]
            + [p.name for p in self.settings.factor_files],
            gwp_sets=["AR5", "AR6"],
            scope3_categories=[
                metadata_schemas.CategoryOut(value=int(c), label=c.label) for c in Scope3Category
            ],
            llm_enabled=self.llm_available(),
            demo_available=self._demo_file("uk_demo_activities.csv") is not None,
            public_demo=self.settings.public_demo,
        )

    def llm_available(self) -> bool:
        """Retain the existing llm available transport/composition boundary."""
        if not self.settings.llm_enabled:
            return False
        try:
            import anthropic  # noqa: F401
        except ImportError:
            return False
        return True

    def factors(
        self,
        search: str | None,
        scope: int | None,
        spend_only: bool,
        limit: int,
        offset: int,
    ) -> factors_schemas.FactorPage:
        """Adapt the existing feature use case and its explicit HTTP projection."""
        total, page = catalog.page(
            self.spend_factors if spend_only else self._factor_list, search, scope, limit, offset
        )
        return factors_schemas.FactorPage(total=total, items=[_to_factor_out(f) for f in page])
