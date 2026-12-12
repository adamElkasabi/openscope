"""Factor CSV input/output, preserving columns, precision, origin and row policy.

Comments are filtered as historically; reported row numbers count parsed CSV lines,
not original physical lines. No network or dataset-selection policy belongs here.
"""

from __future__ import annotations

import csv
from collections.abc import Iterable, Iterator
from pathlib import Path

from openscope.factors.domain.models import EmissionFactor, FactorStatus
from openscope.factors.domain.registry import FactorRegistry
from openscope.shared.errors import FactorError
from openscope.shared.reporting import EnergySource, Scope, Scope2Method, Scope3Category

__all__ = ["CSV_COLUMNS", "load_factor_csv", "read_factor_rows", "write_factor_csv"]

CSV_COLUMNS = [
    "factor_id",
    "name",
    "activity_unit",
    "co2_kg",
    "ch4_kg",
    "n2o_kg",
    "other_gases",
    "co2e_kg",
    "gwp_basis",
    "scope",
    "scope3_category",
    "scope2_method",
    "region",
    "year",
    "source",
    "source_url",
    "status",
    "notes",
    "energy_kwh_per_unit",
    "energy_source",
    "biogenic_co2_kg",
    "fossil_share",
    "nuclear_share",
    "renewable_share",
    "cat3_factor_ids",
]


def _num(x: float | None) -> str:
    return "" if x is None else f"{x:.10g}"


def _to_row(f: EmissionFactor) -> dict[str, str]:
    other = ";".join(f"{g}={_num(v)}" for g, v in f.gases.items() if g not in ("CO2", "CH4", "N2O"))
    return {
        "factor_id": f.factor_id,
        "name": f.name,
        "activity_unit": f.activity_unit,
        "co2_kg": _num(f.gases.get("CO2")),
        "ch4_kg": _num(f.gases.get("CH4")),
        "n2o_kg": _num(f.gases.get("N2O")),
        "other_gases": other,
        "co2e_kg": _num(f.co2e_kg),
        "gwp_basis": f.gwp_basis or "",
        "scope": str(int(f.scope)) if f.scope else "",
        "scope3_category": str(int(f.scope3_category)) if f.scope3_category else "",
        "scope2_method": f.scope2_method.value if f.scope2_method else "",
        "region": f.region,
        "year": str(f.year) if f.year else "",
        "source": f.source,
        "source_url": f.source_url or "",
        "status": f.status.value,
        "notes": f.notes or "",
        "energy_kwh_per_unit": _num(f.energy_kwh_per_unit),
        "energy_source": f.energy_source.value if f.energy_source else "",
        "biogenic_co2_kg": _num(f.biogenic_co2_kg),
        "fossil_share": _num(f.fossil_share),
        "nuclear_share": _num(f.nuclear_share),
        "renewable_share": _num(f.renewable_share),
        "cat3_factor_ids": ";".join(f.cat3_factor_ids),
    }


def _opt(row: dict[str, str], key: str) -> str | None:
    value = (row.get(key) or "").strip()
    return value or None


def _share(row: dict[str, str], key: str) -> float | None:
    value = _opt(row, key)
    return None if value is None else float(value)


def _parse_row(row: dict[str, str], line: int, origin: str) -> EmissionFactor:
    try:
        gases: dict[str, float] = {}
        for col, gas in (("co2_kg", "CO2"), ("ch4_kg", "CH4"), ("n2o_kg", "N2O")):
            if (v := _opt(row, col)) is not None:
                gases[gas] = float(v)
        if other := _opt(row, "other_gases"):
            for pair in other.split(";"):
                gas, _, kg = pair.partition("=")
                gases[gas.strip().upper()] = float(kg)

        scope = _opt(row, "scope")
        cat = _opt(row, "scope3_category")
        s2 = _opt(row, "scope2_method")
        year = _opt(row, "year")
        co2e = _opt(row, "co2e_kg")
        return EmissionFactor(
            factor_id=row["factor_id"].strip(),
            name=row["name"].strip(),
            activity_unit=row["activity_unit"].strip(),
            gases=gases,
            co2e_kg=float(co2e) if co2e else None,
            gwp_basis=_opt(row, "gwp_basis"),
            scope=Scope(int(scope)) if scope else None,
            scope3_category=Scope3Category(int(cat)) if cat else None,
            scope2_method=Scope2Method(s2) if s2 else None,
            region=_opt(row, "region") or "GLOBAL",
            year=int(year) if year else None,
            source=row["source"].strip(),
            source_url=_opt(row, "source_url"),
            status=FactorStatus(_opt(row, "status") or "reference"),
            notes=_opt(row, "notes"),
            energy_kwh_per_unit=float(e) if (e := _opt(row, "energy_kwh_per_unit")) else None,
            energy_source=EnergySource(src) if (src := _opt(row, "energy_source")) else None,
            biogenic_co2_kg=float(b) if (b := _opt(row, "biogenic_co2_kg")) else None,
            fossil_share=_share(row, "fossil_share"),
            nuclear_share=_share(row, "nuclear_share"),
            renewable_share=_share(row, "renewable_share"),
            cat3_factor_ids=tuple(
                x.strip() for x in (_opt(row, "cat3_factor_ids") or "").split(";") if x.strip()
            ),
        )
    except (KeyError, ValueError) as exc:
        raise FactorError(f"{origin}:{line}: invalid factor row: {exc}") from exc


def read_factor_rows(fh: Iterable[str], origin: str) -> Iterator[EmissionFactor]:
    """Parse factor CSV records, skipping comment lines.

    Args:
        fh: Iterable text lines owned and closed by the caller.
        origin: Source label included in row-validation failures.

    Yields:
        Validated factors in input order.

    Raises:
        FactorError: If a row cannot be converted to a valid factor.
    """
    reader = csv.DictReader(line for line in fh if not line.lstrip().startswith("#"))
    for i, row in enumerate(reader, start=2):
        yield _parse_row(row, i, origin)


def load_factor_csv(path: str | Path) -> FactorRegistry:
    """Load a UTF-8 factor CSV and close it even if parsing or insertion fails.

    Args:
        path: Source CSV path.

    Returns:
        A pure in-memory registry in source order.

    Raises:
        OSError: If the file cannot be read.
        FactorError: If a row is invalid or factor identifiers are duplicated.
    """
    path = Path(path)
    with path.open(newline="", encoding="utf-8") as fh:
        return FactorRegistry(read_factor_rows(fh, str(path)))


def write_factor_csv(
    factors: Iterable[EmissionFactor], path: str | Path, header_comment: str | None = None
) -> None:
    """Write factors using historical column order, precision and newline rules.

    Args:
        factors: Factors to write, in output order.
        path: Destination CSV path.
        header_comment: Optional text prefixed with comment markers, line by line.

    Raises:
        OSError: If the output cannot be written.
    """
    with Path(path).open("w", newline="", encoding="utf-8") as fh:
        if header_comment:
            for line in header_comment.splitlines():
                fh.write(f"# {line}\n")
        writer = csv.DictWriter(fh, fieldnames=CSV_COLUMNS, lineterminator="\n")
        writer.writeheader()
        for f in factors:
            writer.writerow(_to_row(f))
