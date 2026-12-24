from __future__ import annotations

from openscope.reporting.domain.models import Disclosure, Framework, Row


def disclosure(year: int | None = 2025) -> Disclosure:
    return Disclosure(
        framework=Framework.ESRS,
        title="Example",
        reporting_year=year,
        prior_year=2024,
        base_year=2024,
        rows=[
            Row(
                key="scope1",
                label="Scope 1",
                reference="E1-6",
                unit="tCO2e",
                current=123.4567,
                prior=100,
                base=100,
            )
        ],
        checks=[],
        basis=[],
        revenue_currency=None,
    )
