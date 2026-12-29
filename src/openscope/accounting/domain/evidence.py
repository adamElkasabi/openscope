"""Per-figure evidence: which factor record, from which dataset, under which method."""

from __future__ import annotations

import hashlib
import json

from openscope.factors.domain.edition import edition_key
from openscope.factors.domain.models import EmissionFactor

METHODOLOGY_VERSION = "openscope-accounting-2026.1"


def factor_dataset(factor: EmissionFactor) -> str:
    """Name the dataset edition a factor belongs to, without guessing a year."""
    edition = edition_key(factor.factor_id)
    return f"{factor.source} {edition[1]}" if edition else factor.source


def factor_evidence(factor: EmissionFactor) -> dict[str, str]:
    """Pin one factor record: dataset, canonical record digest and methodology version.

    The digest covers the fields that change a calculation, so an assurer can re-derive it
    from a published factor file and compare. It is deliberately independent of the
    narrative ``trace`` text.
    """
    record = {
        "factor_id": factor.factor_id,
        "source": factor.source,
        "status": factor.status,
        "activity_unit": factor.activity_unit,
        "gwp_basis": factor.gwp_basis,
        "co2e_kg": factor.co2e_kg,
        "gases": factor.gases,
        "energy_kwh_per_unit": factor.energy_kwh_per_unit,
        "biogenic_co2_kg": factor.biogenic_co2_kg,
        "region": factor.region,
        "year": factor.year,
    }
    payload = json.dumps(record, sort_keys=True, separators=(",", ":"), default=str)
    return {
        "factor_dataset": factor_dataset(factor),
        "factor_record_sha256": hashlib.sha256(payload.encode()).hexdigest(),
        "methodology_version": METHODOLOGY_VERSION,
    }
