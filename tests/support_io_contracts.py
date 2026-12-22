"""Genuine accepted-12c activity CSV, result CSV and JSON probes before root I/O deletion."""

from __future__ import annotations

import base64
import inspect
import json
from collections.abc import Iterator
from datetime import UTC, date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, cast

from openscope.accounting.domain.models import EmissionResult

READ_CASES: dict[str, bytes | str] = {
    "empty": b"",
    "header-only": b"activity_id,quantity,unit,scope\r\n",
    "missing-columns": b"description,other\nhello,world\n",
    "valid": b"activity_id,quantity,unit,scope\na,2,kWh,1\n",
    "bom": b"\xef\xbb\xbfactivity_id,quantity,unit,scope\r\na,0,kWh,2\r\n",
    "unicode-quoted": (
        "activity_id,quantity,unit,scope,description,supplier\n"
        'a,1,kWh,1,"A, B","\u0645\u0648\u0631\u062f"\n'.encode()
    ),
    "embedded-newline": b'activity_id,quantity,unit,scope,description\na,1,kWh,1,"one\ntwo"\n',
    "stripped-values": (
        b"activity_id,quantity,unit,scope,description,factor_id,site\n"
        b" a , 1.25 , kWh , 1 , hello , F , S \n"
    ),
    "blank-optionals": b"activity_id,quantity,unit,scope,factor_id,site,supplier\na,1,kWh,1, , ,\n",
    "blank-required": b"activity_id,quantity,unit,scope\na, ,kWh,1\n",
    "negative": b"activity_id,quantity,unit,scope\na,-1,kWh,1\n",
    "non-numeric": b"activity_id,quantity,unit,scope\na,no,kWh,1\n",
    "nan": b"activity_id,quantity,unit,scope\na,nan,kWh,1\n",
    "infinity": b"activity_id,quantity,unit,scope\na,inf,kWh,1\n",
    "invalid-scope": b"activity_id,quantity,unit,scope\na,1,kWh,4\n",
    "scope3-no-category": b"activity_id,quantity,unit,scope\na,1,kWh,3\n",
    "scope3-category": (
        b"activity_id,quantity,unit,scope,scope3_category,method\na,1,USD,3,1,spend_based\n"
    ),
    "scope1-category": b"activity_id,quantity,unit,scope,scope3_category\na,1,kWh,1,1\n",
    "scope2-market": b"activity_id,quantity,unit,scope,scope2_method\na,1,kWh,2,market_based\n",
    "invalid-scope2": b"activity_id,quantity,unit,scope,scope2_method\na,1,kWh,1,market_based\n",
    "invalid-method": b"activity_id,quantity,unit,scope,method\na,1,kWh,1,invented\n",
    "dates-price": (
        b"activity_id,quantity,unit,scope,period_start,period_end,price_year\n"
        b"a,1,kWh,1,2024-01-01,2024-12-31,2023\n"
    ),
    "reversed-dates": (
        b"activity_id,quantity,unit,scope,period_start,period_end\n"
        b"a,1,kWh,1,2025-01-01,2024-01-01\n"
    ),
    "invalid-date": b"activity_id,quantity,unit,scope,period_end\na,1,kWh,1,2025-02-30\n",
    "unknown-column": b"activity_id,quantity,unit,scope,synthetic\na,1,kWh,1,ignored\n",
    "unheaded-extras": b"activity_id,quantity,unit,scope\na,1,kWh,1,extra,more\n",
    "ragged-row": b"activity_id,quantity,unit,scope,description\na,1,kWh,1\n",
    "duplicate-columns": b"activity_id,quantity,quantity,unit,scope\na,2,3,kWh,1\n",
    "blank-lines": b"activity_id,quantity,unit,scope\n\na,1,kWh,1\n\nb,2,kWh,2\n",
    "invalid-second-row": b"activity_id,quantity,unit,scope\na,1,kWh,1\nb,-1,kWh,1\n",
    "header-whitespace": b"activity_id,quantity,unit, scope\na,1,kWh,1\n",
    "comment-not-filtered": b"# synthetic comment\nactivity_id,quantity,unit,scope\na,1,kWh,1\n",
    "invalid-utf8": b"activity_id,quantity,unit,scope\na,1,\xff,1\n",
    "missing-file": "missing",
    "directory": "directory",
}
WRITE_CASES = [
    "empty",
    "one",
    "three",
    "overwrite",
    "generator-failure",
    "missing-parent",
    "directory",
    "malformed-row",
    "reordered-columns",
]
JSON_CASES = [
    "none",
    "unicode",
    "dates",
    "datetime",
    "nested",
    "tuple",
    "nonfinite",
    "unsupported",
    "unsupported-key",
    "circular",
]
CASES = [
    "metadata",
    *("read:" + name for name in READ_CASES),
    *("write:" + name for name in WRITE_CASES),
    *("json:" + name for name in JSON_CASES),
]


def owners() -> tuple[Any, Any, Any]:
    """Use the three canonical owners; only imports changed after the pristine captures."""
    from openscope.infrastructure.files import activities, results
    from openscope.infrastructure.serialization import json_output

    return activities, results, json_output


def result(index: int = 0) -> EmissionResult:
    """A valid synthetic result with precision, enum and attachment fields worth preserving."""
    return EmissionResult.model_validate(
        {
            "activity_id": f"synthetic-{index}",
            "scope": [1, 2, 3][index % 3],
            "scope3_category": 1 if index % 3 == 2 else None,
            "scope2_method": "market_based" if index % 3 == 1 else None,
            "method": "average_data",
            "factor_id": "synthetic,F",
            "factor_source": "Synthetic\nsource",
            "factor_status": "illustrative",
            "gwp_set": "AR6",
            "quantity": 1.2345678912,
            "unit": "kWh",
            "converted_quantity": 1.2345678912,
            "factor_unit": "kWh",
            "gas_kg": {"CO2": 1.123456789123, "CH4": 0.00000000051, "N2O": -0.00000000041},
            "co2e_kg": 12.1234567895,
            "data_quality_score": 3,
            "trace": ["Synthetic, quoted", "\u0645\u0635\u062f\u0631", "line\nbreak"],
        }
    )


def probe(case: str) -> Any:
    """Keep full output/error/iteration effects; normalize only the random temporary root."""
    activities, results, serializer = owners()
    if case == "metadata":
        return {
            "activity_columns": activities.ACTIVITY_COLUMNS,
            "result_columns": results.RESULT_COLUMNS,
            "signatures": {
                name: str(inspect.signature(getattr(owner, name)))
                for owner, name in [
                    (activities, "read_activities"),
                    (results, "write_results"),
                    (serializer, "dumps_json"),
                ]
            },
        }
    with TemporaryDirectory(prefix="openscope-io-", dir="/var/tmp") as folder:
        base = Path(folder)
        trace: list[str] = []
        output = base / "results.csv"
        try:
            if case.startswith("read:"):
                kind = case[5:]
                data = READ_CASES[kind]
                path = base / "activities.csv"
                if data == "directory":
                    path.mkdir()
                elif isinstance(data, bytes):
                    path.write_bytes(data)
                rows = activities.read_activities(str(path) if kind == "valid" else path)
                return {
                    "rows": [row.model_dump(mode="json") for row in rows],
                    "spend_year": [row.spend_year for row in rows],
                }
            if case.startswith("write:"):
                kind = case[6:]
                values = [
                    result(i) for i in range(3 if kind == "three" else 0 if kind == "empty" else 1)
                ]
                if kind == "overwrite":
                    output.write_bytes(b"old synthetic data\n")
                elif kind == "missing-parent":
                    output = base / "missing" / "results.csv"
                elif kind == "directory":
                    output.mkdir()
                elif kind == "malformed-row":
                    values = [cast(Any, EmissionResult).model_construct(activity_id="synthetic")]

                def generate() -> Iterator[EmissionResult]:
                    trace.append("iterate")
                    for value in values:
                        trace.append("yield:" + value.activity_id)
                        yield value
                    if kind == "generator-failure":
                        trace.append("raise")
                        raise ValueError("synthetic generator failure")

                original = list(results.RESULT_COLUMNS)
                try:
                    if kind == "reordered-columns":
                        results.RESULT_COLUMNS.reverse()
                    results.write_results(generate(), str(output) if kind == "one" else output)
                finally:
                    results.RESULT_COLUMNS[:] = original
                return {"bytes": base64.b64encode(output.read_bytes()).decode(), "trace": trace}
            kind = case[5:]
            values_json: dict[str, Any] = {
                "none": None,
                "unicode": {"synthetic": "\u0645\u0635\u062f\u0631 \u00e9"},
                "dates": [date(2024, 2, 29), date(1, 1, 1)],
                "datetime": datetime(2025, 1, 2, 3, 4, 5, 6789, tzinfo=UTC),
                "nested": {"period": date(2025, 12, 31), "values": [1.25, True, None]},
                "tuple": ("synthetic", 2),
                "nonfinite": [float("nan"), float("inf"), -float("inf")],
                "unsupported": object(),
                "unsupported-key": {date(2025, 1, 1): "synthetic"},
            }
            cycle: list[Any] = []
            cycle.append(cycle)
            values_json["circular"] = cycle
            return {"text": serializer.dumps_json(values_json[kind])}
        except Exception as error:
            return {
                "error": type(error).__name__,
                "message": str(error).replace(str(base), "<root>"),
                "cause": type(error.__cause__).__name__ if error.__cause__ is not None else None,
                "trace": trace,
                "partial_output": base64.b64encode(output.read_bytes()).decode()
                if output.is_file()
                else None,
            }


def canonical_probe(case: str) -> Any:
    """Canonicalize JSON shape only; preserve complete output/error/byte evidence."""
    return json.loads(json.dumps(probe(case), sort_keys=True, default=str))
