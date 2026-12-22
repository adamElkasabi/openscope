"""Synthetic accepted13a provider reports, workbook lifetime and CLI byte/error contracts."""

from __future__ import annotations

import ast
import base64
import contextlib
import csv
import dataclasses
import importlib
import inspect
import io
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from unittest.mock import patch

PROVIDERS = ("aib", "desnz", "eea", "useeio")
VARIANTS = {
    "aib": [
        "basic",
        "percent",
        "comma",
        "missing-residual",
        "bad-mix",
        "negative-mix",
        "missing-mix",
        "unknown-country",
        "duplicate-country",
        "sorted",
        "empty",
        "bad-header",
        "missing-column",
        "zero",
        "negative",
        "nan",
        "short",
        "unrecognised-code",
    ],
    "desnz": [
        "basic",
        "unreconciled",
        "ar4",
        "unknown-unit",
        "energy-row",
        "blank",
        "bad-header",
        "missing-header",
        "short",
        "invalid-number",
        "negative",
        "zero",
        "partial-gases",
        "gas-only",
        "duplicate-gas",
        "unknown-ghg",
        "energy",
        "biogenic",
        "cat3",
        "cat3-ambiguous",
        "refrigerant",
    ],
    "eea": [
        "basic",
        "first-year",
        "markup",
        "unknown",
        "all-unknown",
        "empty",
        "missing",
        "no-years",
        "short",
        "zero",
        "negative",
        "nan",
        "comma",
        "bool",
        "non-string-country",
        "duplicate",
        "out-of-order",
        "bad-shape",
    ],
    "useeio": [
        "basic",
        "reconciled",
        "unreconciled",
        "zero",
        "negative",
        "nan",
        "unknown-gases",
        "invalid-number",
        "duplicate",
        "sorted",
        "no-published-match",
        "co2e-only",
        "header-only",
        "bad-header",
        "missing",
        "bom",
        "absolute-tolerance",
        "relative-tolerance",
        "pseudo-gas",
        "empty-code",
        "custom-year",
    ],
}
WORKBOOK_CASES = [
    "valid",
    "explicit-year",
    "missing-sheet",
    "no-year",
    "parse-error",
    "missing-file",
    "optional-missing",
    "load-error",
]
CASES = [
    *(p + ":" + v for p in PROVIDERS for v in VARIANTS[p]),
    *(p + ":workbook:" + v for p in ("aib", "desnz") for v in WORKBOOK_CASES),
    *(p + ":cli:" + v for p in PROVIDERS for v in ("valid", "invalid", "missing")),
    "eea:json:valid",
    "eea:json:invalid",
    "eea:json:missing",
    "eea:json:bad-shape",
    "metadata",
]
DHEADER = (
    "ID",
    "Scope",
    "Level 1",
    "Level 2",
    "Level 3",
    "Level 4",
    "Column Text",
    "UOM",
    "GHG/Unit",
    "GHG Conversion Factor 2025",
)
UHEADER = (
    "2017 NAICS Code",
    "2017 NAICS Title",
    "GHG",
    "Unit",
    "Supply Chain Emission Factors without Margins",
    "Margins of Supply Chain Emission Factors",
    "Supply Chain Emission Factors with Margins",
    "Reference USEEIO Code",
)


def owner(provider: str) -> Any:
    """Resolve canonical native owners; only this path changed after pristine capture."""
    return importlib.import_module("openscope.infrastructure.files.factor_importers." + provider)


def aib_rows(variant: str) -> tuple[list[Any], list[Any], list[Any]]:
    co2: list[Any] = [("Country code", "Production mix CO2", "Residual mix CO2"), ("DE", 250, 500)]
    rm: list[Any] = [(None, "RE Total", "Nuclear", "FO Total"), ("DE", 0.2, 0.3, 0.5)]
    pm = [*rm]
    if variant == "percent":
        rm[1] = ("DE", "20%", "30%", "50%")
    elif variant == "comma":
        co2[1] = ("DE", "250,5", "500,1")
    elif variant == "missing-residual":
        co2[1] = ("DE", 250, "NA")
    elif variant == "bad-mix":
        rm[1] = ("DE", 0.2, 0.3, 0.1)
    elif variant == "negative-mix":
        rm[1] = ("DE", -0.1, 0.3, 0.8)
    elif variant == "missing-mix":
        rm.pop()
    elif variant == "unknown-country":
        co2[1] = ("ZZ", 250, 500)
    elif variant == "duplicate-country":
        co2.append(("DE", 111, 222))
    elif variant == "sorted":
        co2 += [("FR", 20, 30), ("AT", 50, 60)]
    elif variant == "empty":
        co2.pop()
    elif variant == "bad-header":
        co2 = [("not", "a", "header")]
    elif variant == "missing-column":
        co2[0] = ("Country code", "unknown", "Residual mix CO2")
    elif variant in {"zero", "negative", "nan"}:
        co2[1] = ("DE", {"zero": 0, "negative": -1, "nan": float("nan")}[variant], 500)
    elif variant == "short":
        co2[1] = ("DE",)
    elif variant == "unrecognised-code":
        co2[1] = ("de", 250, 500)
    return co2, rm, pm


def desnz_rows(variant: str) -> list[Any]:
    meta = (
        "Scope 2",
        "UK electricity",
        "Electricity generated",
        "Electricity: UK",
        "kWh",
        None,
        "kWh",
    )
    values: list[Any] = [
        ("7_400_4000_5_1", *meta, "kg CO2e", 0.177),
        ("7_400_4000_5_2", *meta, "kg CO2e of CO2 per unit", 0.17489),
        ("7_400_4000_5_3", *meta, "kg CO2e of CH4 per unit", 0.0009),
        ("7_400_4000_5_4", *meta, "kg CO2e of N2O per unit", 0.00122),
    ]
    if variant == "unreconciled":
        values[1] = (*values[1][:-1], 0.5)
    elif variant == "ar4":
        values = [
            (
                "12_1_1_1_1",
                "Scope 3",
                "WTT- bioenergy",
                "Biofuel",
                "Synthetic",
                None,
                None,
                "litres",
                "kg CO2e",
                0.5,
            )
        ]
    elif variant in {
        "unknown-unit",
        "energy-row",
        "blank",
        "invalid-number",
        "negative",
        "zero",
        "unknown-ghg",
    }:
        row = list(values[0])
        index, value = {
            "unknown-unit": (7, "furlongs"),
            "energy-row": (8, "kWh (Net CV)"),
            "blank": (9, None),
            "invalid-number": (9, "not-a-number"),
            "negative": (9, -1),
            "zero": (9, 0),
            "unknown-ghg": (8, "invented"),
        }[variant]
        row[index] = value
        values = [tuple(row)]
    elif variant == "bad-header":
        return [("ID", "Scope")]
    elif variant == "missing-header":
        return [("Synthetic workbook",)]
    elif variant == "short":
        values = [("7_400_4000_5_1",)]
    elif variant == "partial-gases":
        values.pop()
    elif variant == "gas-only":
        values.pop(0)
    elif variant == "duplicate-gas":
        values.append((*values[1][:-1], 0.1))
    elif variant in {"energy", "biogenic"}:
        fuel = ("Scope 1", "Fuels", "Liquid fuels", "Synthetic fuel", None, None)
        values = [
            ("1_1_1_1_1", *fuel, "litres", "kg CO2e", 2.5),
            ("1_1_1_2_1", *fuel, "kWh (Net CV)", "kg CO2e", 0.25),
        ]
        if variant == "biogenic":
            values.append(
                (
                    "99_1_1_1_1",
                    "Outside of Scopes",
                    "Fuels",
                    "Liquid fuels",
                    "Synthetic fuel",
                    None,
                    None,
                    "litres",
                    "kg CO2e of CO2 per unit",
                    0.2,
                )
            )
    elif variant in {"cat3", "cat3-ambiguous"}:
        values += [
            (
                "15_1_4000_5_1",
                "Scope 3",
                "WTT- UK electricity",
                "Electricity generated",
                "Electricity: UK",
                "kWh",
                None,
                "kWh",
                "kg CO2e",
                0.03,
            )
        ]
        if variant == "cat3-ambiguous":
            values.append(
                (
                    "15_2_4000_5_1",
                    "Scope 3",
                    "WTT- UK electricity",
                    "Other",
                    "Other",
                    "kWh",
                    None,
                    "kWh",
                    "kg CO2e",
                    0.04,
                )
            )
    elif variant == "refrigerant":
        values = [
            (
                "1_2_1_1_1",
                "Scope 1",
                "Refrigerant & other",
                "Synthetic",
                None,
                None,
                None,
                "kg",
                "kg CO2e",
                100,
            )
        ]
    return [("Synthetic preamble",), DHEADER, *values, ("END",) + (None,) * 9]


def eea_data(variant: str) -> dict[str, Any]:
    data: dict[str, Any] = {
        "Countries": ["Sweden", "<b>EU-27</b>", "Germany", "Atlantis"],
        "2014": [11, 300, 500, 1],
        "2024": [6, 183, 291, 1],
        "2025": [7, 178, "", 1],
    }
    if variant == "markup":
        data["Countries"] = [" <b>Sweden</b> ", "EU27", "Germany", "Atlantis"]
    elif variant == "unknown":
        data["Countries"][0] = "Synthetic unknown"
    elif variant == "all-unknown":
        data["Countries"] = ["Atlantis"] * 4
    elif variant == "empty":
        data["Countries"] = []
    elif variant == "missing":
        return {}
    elif variant == "no-years":
        data = {"Countries": ["Sweden"], "unknown": [1]}
    elif variant == "short":
        data["2024"] = []
    elif variant in {"zero", "negative", "nan", "comma", "bool"}:
        data["2024"][0] = {"zero": 0, "negative": -1, "nan": "nan", "comma": "1,234", "bool": True}[
            variant
        ]
    elif variant == "non-string-country":
        data["Countries"][0] = None
    elif variant == "duplicate":
        data["Countries"][2] = "Sweden"
    elif variant == "out-of-order":
        data = {"2025": data["2025"], "Countries": data["Countries"], "2024": data["2024"]}
    elif variant == "bad-shape":
        return {"visualization": None}
    return {"visualization": {"dataSources": data}}


def useeio_files(base: Path, variant: str) -> tuple[Path, Path | None]:
    by, total = base / "byghg.csv", base / "co2e.csv"
    rows: list[Any] = [
        ("100001", "Synthetic title", "Carbon dioxide", "kg/USD", 0, 0, 0.5, "X"),
        ("100001", "Synthetic title", "Methane", "kg/USD", 0, 0, 0.001, "X"),
    ]
    published = 0.528
    if variant in {
        "zero",
        "negative",
        "nan",
        "invalid-number",
        "unknown-gases",
        "pseudo-gas",
        "empty-code",
    }:
        row = list(rows[0])
        index, value = {
            "zero": (6, 0),
            "negative": (6, -1),
            "nan": (6, "nan"),
            "invalid-number": (6, "bad"),
            "unknown-gases": (2, "Synthetic gas"),
            "pseudo-gas": (2, "HFCs and PFCs, unspecified"),
            "empty-code": (0, ""),
        }[variant]
        row[index] = value
        rows = [tuple(row)]
    elif variant == "duplicate":
        rows += rows
    elif variant == "sorted":
        rows = [("999999", *rows[0][1:]), *rows, ("000001", *rows[0][1:])]
    elif variant == "unreconciled":
        published = 0.9
    elif variant == "absolute-tolerance":
        published += 0.0006
    elif variant == "relative-tolerance":
        published += 0.002
    elif variant == "header-only":
        rows = []
    if variant == "missing":
        return by, None
    with by.open("w", newline="", encoding="utf-8-sig" if variant == "bom" else "utf-8") as f:
        w = csv.writer(f)
        w.writerow(("bad", "header") if variant == "bad-header" else UHEADER)
        w.writerows(rows)
    need_total = variant in {
        "reconciled",
        "unreconciled",
        "no-published-match",
        "co2e-only",
        "absolute-tolerance",
        "relative-tolerance",
    }
    if need_total:
        with total.open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(UHEADER)
            w.writerow(
                (
                    "999999" if variant == "no-published-match" else "100001",
                    "Synthetic title",
                    "All GHGs",
                    "kg/USD",
                    0.4,
                    0,
                    published,
                    "X",
                )
            )
        if variant == "co2e-only":
            with by.open("w", newline="") as f:
                w = csv.writer(f)
                w.writerow(UHEADER)
                w.writerow(("100001", "Synthetic", "Carbon dioxide", "kg/USD", 0, 0, 0, "X"))
    return by, total if need_total else None


def report_value(report: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for field in dataclasses.fields(report):
        value = getattr(report, field.name)
        out[field.name] = (
            [v.model_dump(mode="json") for v in value]
            if field.name == "factors"
            else sorted(value)
            if isinstance(value, set)
            else value
        )
    return out


def write_workbook(base: Path, provider: str, variant: str) -> Path:
    import openpyxl

    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    if provider == "aib":
        sheets = dict(
            zip(
                ("CO2", "Residual Mixes", "Production Mix"),
                aib_rows("bad-header" if variant == "parse-error" else "basic"),
                strict=True,
            )
        )
    else:
        sheets = {
            "Factors by Category": desnz_rows("bad-header" if variant == "parse-error" else "basic")
        }
        if variant == "no-year":
            sheets["Factors by Category"][1] = (*DHEADER[:-1], "GHG Conversion Factor")
    if variant == "missing-sheet":
        sheets = {"Synthetic other": [("empty",)]}
    for name, rows in sheets.items():
        ws = wb.create_sheet(name)
        for row in rows:
            ws.append(list(row))
    path = base / ("synthetic.xlsx" if variant == "no-year" else "synthetic-2025.xlsx")
    wb.save(path)
    wb.close()
    return path


def probe(case: str) -> Any:
    if case == "metadata":
        return {
            p: {
                name: str(inspect.signature(getattr(owner(p), name)))
                for name in {
                    "aib": ["parse", "read_workbook", "ImportReport"],
                    "desnz": ["parse_rows", "link_cat3", "read_workbook", "ImportReport"],
                    "eea": ["parse", "read_json", "ImportReport"],
                    "useeio": ["import_factors", "ImportReport"],
                }[p]
            }
            for p in PROVIDERS
        }
    provider, variant = case.split(":", 1)
    module = owner(provider)
    trace: list[Any] = []
    with TemporaryDirectory(prefix="openscope-provider-", dir="/var/tmp") as folder:
        base = Path(folder)
        try:
            if variant.startswith("cli:"):
                from openscope.interfaces.cli.main import main

                kind = variant[4:]
                if provider in {"aib", "desnz"}:
                    source = write_workbook(
                        base, provider, "valid" if kind == "valid" else "missing-sheet"
                    )
                    args = ["import-" + provider, str(source)]
                elif provider == "eea":
                    source = base / "figure.json"
                    source.write_text(
                        json.dumps(eea_data("basic" if kind == "valid" else "missing"))
                    )
                    args = ["import-eea", str(source)]
                else:
                    source, _ = useeio_files(base, "basic" if kind == "valid" else "unknown-gases")
                    args = ["import-useeio", str(source)]
                if kind == "missing":
                    source.unlink()
                output = base / "factors.csv"
                stdout, stderr = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                    code = main([*args, "--out", str(output)])
                return {
                    "code": code,
                    "stdout": stdout.getvalue().replace(str(base), "<root>"),
                    "stderr": stderr.getvalue().replace(str(base), "<root>"),
                    "csv": base64.b64encode(output.read_bytes()).decode()
                    if output.exists()
                    else None,
                }
            if variant.startswith("workbook:"):
                kind = variant[9:]
                if kind == "optional-missing":
                    original_import = __import__

                    def missing(name: str, *args: Any, **kwargs: Any) -> Any:
                        if name == "openpyxl":
                            raise ImportError("synthetic optional dependency missing")
                        return original_import(name, *args, **kwargs)

                    with patch("builtins.__import__", side_effect=missing):
                        return report_value(module.read_workbook(base / "missing.xlsx"))
                if kind in {"missing-file", "load-error"}:
                    path = base / "missing.xlsx"
                    if kind == "load-error":
                        path.write_bytes(b"synthetic non-workbook")
                    return report_value(module.read_workbook(path))
                path = write_workbook(base, provider, kind)
                import openpyxl

                load = openpyxl.load_workbook

                def loaded(*args: Any, **kwargs: Any) -> Any:
                    trace.append(["load", str(args[0]).replace(str(base), "<root>"), kwargs])
                    wb = load(*args, **kwargs)
                    close = wb.close

                    def closed() -> None:
                        trace.append("close")
                        close()

                    wb.close = closed
                    return wb

                with patch.object(openpyxl, "load_workbook", side_effect=loaded):
                    report = module.read_workbook(
                        path, 2026 if kind in {"explicit-year", "parse-error"} else None
                    )
                return {"report": report_value(report), "trace": trace}
            if variant.startswith("json:"):
                path = base / "figure.json"
                kind = variant[5:]
                if kind != "missing":
                    path.write_text(
                        "not-json"
                        if kind == "invalid"
                        else json.dumps(eea_data("missing" if kind == "bad-shape" else "basic"))
                    )
                report = module.read_json(path)
            elif provider == "aib":
                report = module.parse(*aib_rows(variant), 2025)
            elif provider == "desnz":
                report = module.parse_rows(desnz_rows(variant), 2025)
            elif provider == "eea":
                report = module.parse(eea_data(variant), 2025 if variant == "first-year" else 2015)
            else:
                by, total = useeio_files(base, variant)
                report = module.import_factors(
                    by, total, year=2024 if variant == "custom-year" else 2022
                )
            return report_value(report)
        except Exception as error:
            message = str(error).replace(str(base), "<root>")
            # Only set-repr order in the original EPA required-header error is nondeterministic.
            if provider == "useeio" and "(expected {" in message:
                message = re.sub(
                    r"\(expected (\{.*\})\)",
                    lambda m: "(expected " + repr(sorted(ast.literal_eval(m[1]))) + ")",
                    message,
                )
            return {
                "error": type(error).__name__,
                "message": message,
                "cause": type(error.__cause__).__name__ if error.__cause__ else None,
                "trace": trace,
            }


def canonical_probe(case: str) -> Any:
    return json.loads(json.dumps(probe(case), sort_keys=True, default=str))
